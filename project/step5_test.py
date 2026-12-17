import sys
from src.generator import Generator
from src.project.retriever import Retriever
from src.project.rewriter import make_rewriter

sys.stdout.reconfigure(encoding="utf-8")
retriever = Retriever(rewriter=make_rewriter())
gen = Generator()

questions = [
    "What was the consolidated profit after tax in FY25?",
    "Compare total assets in FY24 and FY26",
    "What are the terms of reference of the Nomination and Remuneration Committee?",
]
for q in questions:
    hits = retriever.retrieve(q)
    ans = gen.answer(q, hits)
    print("\n" + "=" * 78 + f"\nQ: {q}\nsearch queries: {retriever.last_queries}\n")
    print(ans.text)
    print("\nSources:")
    for n in ans.cited:
        m = ans.sources[n]
        print(f"  [{n}] FY {m['fiscal_year']} | {m['basis']} | PDF p.{m['pdf_page']}")
    if not ans.cited:
        print("  (the answer cites no excerpts)")
    if ans.invalid:
        print("  WARNING - cited numbers not in the context:", ans.invalid)