##This script separates “retrieval failed” from “generation failed” using the graded answers.

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from src.project.retriever import Retriever

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
alias = sys.argv[1] if len(sys.argv) > 1 else "bge_small"
store = json.loads((ROOT / "eval" / f"answers_{alias}.json").read_text(encoding="utf-8"))
lines = (ROOT / "eval" / "questions.jsonl").read_text(encoding="utf-8").splitlines()
rows = [json.loads(l) for l in lines if l.strip()]
retriever = Retriever(alias, expand_contd=True)

GRADES = ("correct", "partial", "wrong", "abstained")
tab = defaultdict(Counter)
for q in rows:
    v = store.get(q["id"])
    if not v or v["grade"] not in GRADES:
        continue
    hits = retriever.retrieve(q["question"], rewrite=False)
    gold = {(g["fy"], g["page"]) for g in q["gold"]}
    pages = {(h.metadata["fiscal_year"], h.metadata["pdf_page"]) for h in hits}
    tab["gold page retrieved" if gold & pages else "gold page NOT retrieved"][v["grade"]] += 1

print(f"{'':<26}{'n':>3}" + "".join(f"{g:>10}" for g in GRADES))
for key, c in sorted(tab.items()):
    print(f"{key:<26}{sum(c.values()):>3}" + "".join(f"{c[g]:>10}" for g in GRADES))