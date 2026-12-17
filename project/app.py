import os

import streamlit as st

from src.condense import make_condenser
from src.generator import Generator
from src.project.retriever import ALL_YEARS, Retriever
from src.project.rewriter import make_rewriter

EMBEDDING_MODEL = "bge_small"      # switch to "bge_base" if the test results favour it

st.set_page_config(page_title="ABCL annual report Q&A", page_icon="📊", layout="wide")


@st.cache_resource(show_spinner="Loading models (the first run takes a minute)...")
def load_components():
    retriever = Retriever(EMBEDDING_MODEL, rewriter=make_rewriter(), expand_contd=True)
    return retriever, Generator(), make_condenser()


retriever, generator, condense = load_components()

st.title("Aditya Birla Capital: annual report Q&A")
st.caption("FY2023-24, FY2024-25 and FY2025-26 reports. Citations are PDF page numbers.")

if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.header("Filters")
    years = st.multiselect(
        "Fiscal years", ALL_YEARS, default=ALL_YEARS,
        help="A fiscal year named in your question (for example FY25) overrides this.",
    )
    basis_choice = st.radio(
        "Financial basis", ["Auto", "Standalone", "Consolidated"],
        help="Auto uses the basis named in your question. If none is named, both are searched.",
    )
    use_rewrite = st.toggle(
        "Gemini query rewriting", value=False,
        help="Adds one Gemini call per question. Leave off to save free-tier quota.",
    )
    if st.button("Clear chat"):
        st.session_state.messages = []
        st.rerun()
    st.divider()
    st.caption(f"Model: {os.environ.get('GEMINI_MODEL', 'not set')}")
    st.caption(f"Embedding model: {EMBEDDING_MODEL} (hybrid search)")
    st.caption("Free-tier quotas are per model, per day. Repeated questions are "
               "answered from a local cache and cost nothing.")

basis = None if basis_choice == "Auto" else basis_choice.lower()


def render_assistant(msg):
    st.markdown(msg["content"])
    if msg["sources"]:
        st.markdown("**Sources**")
        for s in msg["sources"]:
            st.markdown(f"- [{s['n']}] FY {s['fy']} · {s['basis']} · PDF page {s['page']}")
    if msg["invalid"]:
        st.warning(f"The answer cites excerpt numbers that were not retrieved: {msg['invalid']}")
    with st.expander("Retrieved excerpts"):
        if msg["standalone"] != msg["question"]:
            st.caption(f"Searched as: {msg['standalone']}")
        for ex in msg["excerpts"]:
            tag = "cited" if ex["cited"] else "retrieved, not cited"
            st.markdown(f"**[{ex['n']}] FY {ex['fy']} · {ex['basis']} · "
                        f"PDF page {ex['page']}** ({tag})")
            st.text(ex["text"])


for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        if m["role"] == "user":
            st.markdown(m["content"])
        else:
            render_assistant(m)

prompt = st.chat_input("Ask about the FY24 to FY26 annual reports")
if prompt:
    history = [("User" if m["role"] == "user" else "Assistant", m["content"])
               for m in st.session_state.messages]
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            with st.spinner("Searching the reports..."):
                standalone = condense(prompt, history)
                notice = ("Your follow-up could not be rewritten (Gemini error), so it was searched exactly as typed. "
                          "Name the fiscal year and basis to be safe." if history and not condense.ok else "")
                hits = retriever.retrieve(standalone, years=years or None,
                                          basis=basis, rewrite=use_rewrite)
                ans = generator.answer(standalone, hits)
        except Exception as e:
            st.session_state.messages.pop()          # drop the unanswered question
            if "429" in str(e) or "RESOURCE_EXHAUSTED" in str(e):
                st.error("The free-tier quota for this Gemini model is used up. "
                         "Try again after it resets, or change GEMINI_MODEL in .env "
                         "and restart the app.")
            else:
                st.error(f"Something went wrong ({type(e).__name__}): {e}")
            st.stop()

        cited_first = sorted(ans.sources, key=lambda n: (n not in ans.cited, n))
        msg = {
            "role": "assistant",
            "content": ans.text,
            "question": prompt,
            "standalone": standalone,
            "notice": notice,
            "invalid": ans.invalid,
            "sources": [
                {"n": n, "fy": ans.sources[n]["fiscal_year"], "basis": ans.sources[n]["basis"],
                 "page": ans.sources[n]["pdf_page"]} for n in ans.cited
            ],
            "excerpts": [
                {"n": n, "fy": ans.sources[n]["fiscal_year"], "basis": ans.sources[n]["basis"],
                 "page": ans.sources[n]["pdf_page"], "text": ans.texts[n], "cited": n in ans.cited}
                for n in cited_first
            ],
        }
        if msg.get("notice"):
            st.warning(msg["notice"])
        render_assistant(msg)
    st.session_state.messages.append(msg)