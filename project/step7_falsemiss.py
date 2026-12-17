import json
import re
import sys
from pathlib import Path

from src.project.retriever import Retriever

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
args = sys.argv[1:]
alias = args[0] if args else "bge_base"
hybrid = "semantic" not in args


def norm(s):
    return re.sub(r"\s+", "", s).lower()


lines = (ROOT / "eval" / "questions.jsonl").read_text(encoding="utf-8").splitlines()
rows = [json.loads(l) for l in lines if l.strip()]
retriever = Retriever(alias, hybrid=hybrid)

for q in rows:
    hits = sorted(retriever.retrieve(q["question"], rewrite=False), key=lambda h: h.distance)[:5]
    gold = {(g["fy"], g["page"]) for g in q["gold"]}
    top = {(h.metadata["fiscal_year"], h.metadata["pdf_page"]) for h in hits}
    if gold & top:
        continue
    evidence = [norm(g["evidence"]) for g in q["gold"] if g.get("evidence") and g["evidence"] != "FILL"]
    alt = sorted({(h.metadata["fiscal_year"], h.metadata["pdf_page"]) for h in hits
                  if any(e in norm(h.text) for e in evidence)})
    if alt:
        print(f"{q['id']}: gold {sorted(gold)} missed, but these retrieved pages contain your "
              f"evidence text: {alt}")