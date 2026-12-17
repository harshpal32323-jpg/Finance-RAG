import sys

from src.project.retriever import Retriever

sys.stdout.reconfigure(encoding="utf-8")
alias = sys.argv[1] if len(sys.argv) > 1 else "bge_base"
q = "What was the consolidated profit after tax in FY25?"

for hybrid in (False, True):
    for expand in (False, True):
        r = Retriever(alias, hybrid=hybrid, expand_contd=expand)
        pages = sorted({h.metadata["pdf_page"] for h in r.retrieve(q, rewrite=False)})
        print(f"{alias} hybrid={hybrid!s:<5} expand_contd={expand!s:<5} "
              f"p418 present: {418 in pages} | pages: {pages}")