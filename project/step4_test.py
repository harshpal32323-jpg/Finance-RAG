import sys
from src.project.retriever import Retriever

sys.stdout.reconfigure(encoding="utf-8")
r = Retriever()

questions = [
    "What was the consolidated profit after tax in FY25?",
    "Compare total assets in FY24 and FY26",
    "What are the terms of reference of the Nomination and Remuneration Committee?",
]
for q in questions:
    print("\n" + "=" * 78 + f"\n{q}")
    for h in r.retrieve(q):
        m = h.metadata
        print(f"{m['fiscal_year']} p{m['pdf_page']:<3} {m['basis']:<13} {m['chunk_type']:<5} "
              f"d={h.distance:.2f} {h.text[:70]!r}")