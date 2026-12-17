import json
import re
from dataclasses import dataclass
from pathlib import Path

try:
    from project.llm import ask
except ImportError:
    try:
        from project.llm import ask
    except ImportError:
        from project.llm import ask

SYSTEM = """You answer questions about Aditya Birla Capital Limited's annual reports.
You are given numbered context excerpts. Each header shows the fiscal year, the accounting basis (standalone, consolidated, or unspecified for narrative pages) and the PDF page.

Rules:
1. Use only the excerpts. If they do not contain the answer, say so plainly. Do not guess and do not use outside knowledge.
2. Every sentence that states a fact or number must end with the excerpt number(s) it came from, like [3] or [3][5]. Cite only numbers that appear in the excerpts.
3. Copy numbers exactly as written, with their unit (for example ₹ crore). Do not convert units or round.
4. Tables often have several columns, such as the current and the previous year. Read the column headings before choosing a number and state which year it belongs to. If the columns are unclear, say so instead of guessing.
5. Never mix standalone and consolidated figures. If both are present and the question does not name one, give both, clearly labelled.
6. Match the meaning of the question, not its exact wording. Reports often name line items differently from the question (for example, "profit after tax" is usually the "Profit for the year" line). Use the matching line and say which line name the report uses.
7. For comparisons across years, list each year's figure first. Calculate a difference or growth rate only from figures in the excerpts and show the calculation. Take each year's figure from that year's own report where possible, because later reports can restate earlier numbers.
8. Start with the direct answer in one or two sentences. If the question asks for a single figure and an excerpt shows it as its own line item, give that figure and do not add sums or extra breakdowns. Add supporting detail only if it changes how the answer should be read. Ignore excerpts that are not about the question."""

CITE = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
_UNIT_GLYPH = re.compile(r"\((?:in\s+)?(?:J|I|H)\s*(?=crore\b|lakh\b|million\b|billion\b)", re.I)
_NUM_GLYPH = re.compile(r"\b[IJH]\s?(?=\d[\d,.]*\s*(?i:crore|lakh|million|billion)\b)")


def fix_units(text):
    """Some pages print the rupee sign as 'I', 'J' or 'H'; normalise it before Gemini or the UI sees it."""
    return _NUM_GLYPH.sub("₹ ", _UNIT_GLYPH.sub("(₹ ", text))


# ---------- page completion ----------

_PAGES = None      # (fiscal_year, pdf_page) -> that page's chunks, in page order


def _page_chunks():
    global _PAGES
    if _PAGES is None:
        path = None
        for p in Path(__file__).resolve().parents:
            if (p / "pyproject.toml").exists():
                path = p / "index_data" / "chunks.jsonl"
                break
        if path is None or not path.exists():
            raise RuntimeError("chunks.jsonl not found (needed for page completion)")
        _PAGES = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                _PAGES.setdefault((row["fiscal_year"], row["pdf_page"]), []).append(row)
    return _PAGES


@dataclass
class _Chunk:
    text: str
    metadata: dict
    distance: float


def complete_pages(hits, n_pages=4):
    """A table is often split over several chunks and retrieval returns only one of them.
    For the best few retrieved pages, add that page's other chunks."""
    if not n_pages:
        return hits
    pages = _page_chunks()
    seen = {(h.metadata["fiscal_year"], h.metadata["pdf_page"], h.text) for h in hits}
    done, extra = set(), []
    for h in sorted(hits, key=lambda x: x.distance):            # best hits first
        key = (h.metadata["fiscal_year"], h.metadata["pdf_page"])
        if key in done:
            continue
        if len(done) >= n_pages:
            break
        done.add(key)
        for row in pages.get(key, []):
            if (key[0], key[1], row["text"]) not in seen:
                seen.add((key[0], key[1], row["text"]))
                meta = {k: v for k, v in row.items() if k not in ("id", "text")}
                extra.append(_Chunk(row["text"], meta, h.distance))
    return list(hits) + extra


# ---------- answering ----------

@dataclass
class Answer:
    text: str
    sources: dict        # excerpt number -> metadata
    texts: dict          # excerpt number -> excerpt text
    cited: list          # valid excerpt numbers the answer cites
    invalid: list        # cited numbers that were not in the context


def build_context(hits):
    ordered = sorted(
        hits, key=lambda h: (h.metadata["fiscal_year"], h.metadata["basis"], h.distance)
    )
    blocks, sources, texts = [], {}, {}
    for i, h in enumerate(ordered, 1):
        m = h.metadata
        body = fix_units(h.text)
        sources[i], texts[i] = m, body
        blocks.append(
            f"[{i}] FY {m['fiscal_year']} | {m['basis']} | PDF page {m['pdf_page']} | "
            f"{m['chunk_type']}\n{body}"
        )
    return "\n\n".join(blocks), sources, texts


class Generator:
    def __init__(self, n_pages=4):
        self.n_pages = n_pages          # pages to complete; 0 switches page completion off

    def answer(self, question, hits):
        """Raises if the Gemini call fails (for example a quota error); the caller handles it."""
        if not hits:
            return Answer("No relevant passages were found in the reports.", {}, {}, [], [])
        hits = complete_pages(hits, self.n_pages)
        context, sources, texts = build_context(hits)
        human = f"Context:\n\n{context}\n\nQuestion: {question}\n\nAnswer:"
        text = ask(SYSTEM, human)

        nums = {int(n) for grp in CITE.findall(text) for n in re.split(r"\s*,\s*", grp)}
        return Answer(
            text=text,
            sources=sources,
            texts=texts,
            cited=sorted(n for n in nums if n in sources),
            invalid=sorted(n for n in nums if n not in sources),
        )