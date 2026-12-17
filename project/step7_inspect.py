import json
import re
import sys
from pathlib import Path

from src.project.retriever import Retriever, detect_basis, detect_years

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent

if len(sys.argv) < 3:
    sys.exit("usage: uv run python step7_inspect.py <model> <question id> [hits to show]")
alias, qid = sys.argv[1], sys.argv[2]
show = int(sys.argv[3]) if len(sys.argv) > 3 else 10


def norm(s):
    return re.sub(r"\s+", "", s).lower()


lines = (ROOT / "eval" / "questions.jsonl").read_text(encoding="utf-8").splitlines()
rows = [json.loads(l) for l in lines if l.strip()]
q = next(r for r in rows if r["id"] == qid)
gold = {(g["fy"], g["page"]) for g in q["gold"]}
evidence = [norm(g["evidence"]) for g in q["gold"] if g.get("evidence") and g["evidence"] != "FILL"]

retriever = Retriever(alias)
hits = sorted(retriever.retrieve(q["question"], rewrite=False), key=lambda h: h.distance)

print(f"{qid} [{q['type']}] {q['question']}")
print(f"years searched: {detect_years(q['question']) or 'all'} | bases: {detect_basis(q['question'])}")
print(f"gold: {sorted(gold)} | retrieved {len(hits)} chunks\n")
for i, h in enumerate(hits[:show], 1):
    m = h.metadata
    marks = []
    if (m["fiscal_year"], m["pdf_page"]) in gold:
        marks.append("GOLD PAGE")
    if any(e in norm(h.text) for e in evidence):
        marks.append("HAS EVIDENCE")
    flat = re.sub(r"\s+", " ", h.text)[:130]
    print(f"{i:>2}. {m['fiscal_year']} p{m['pdf_page']:<4} {m['basis']:<13} {m['chunk_type']:<5} "
          f"d={h.distance:.2f} {' | '.join(marks):<24} {flat}")