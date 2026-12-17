import json
import re
import sys
from pathlib import Path

from src.generator import build_context, complete_pages
from src.project.retriever import Retriever

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
args = sys.argv[1:]
alias = args[0] if args else "bge_small"
complete = "complete" in args
only = next((a for a in args[1:] if re.fullmatch(r"q\d+", a)), None)


def norm(s):
    return re.sub(r"\s+", "", s).lower()


lines = (ROOT / "eval" / "questions.jsonl").read_text(encoding="utf-8").splitlines()
rows = [json.loads(l) for l in lines if l.strip()]
retriever = Retriever(alias, expand_contd=True)       # the configuration the app ships

page_hits = evidence_hits = total = 0
for q in rows:
    if only and q["id"] != only:
        continue
    hits = retriever.retrieve(q["question"], rewrite=False)
    if complete:
        hits = complete_pages(hits)
    gold = {(g["fy"], g["page"]) for g in q["gold"]}
    evidence = [norm(g["evidence"]) for g in q["gold"] if g.get("evidence") and g["evidence"] != "FILL"]
    pages = {(h.metadata["fiscal_year"], h.metadata["pdf_page"]) for h in hits}
    holders = sorted({(h.metadata["fiscal_year"], h.metadata["pdf_page"])
                      for h in hits if any(e in norm(h.text) for e in evidence)})
    page_ok, ev_ok = bool(gold & pages), bool(holders)
    total += 1
    page_hits += page_ok
    evidence_hits += ev_ok
    flag = "  <-- right page, but the answer text is not in the context" if page_ok and not ev_ok else ""
    print(f"{q['id']:<4} [{q['type']:<10}] gold page retrieved: {page_ok!s:<5} "
          f"evidence in context: {ev_ok!s:<5}{flag}")
    if only:
        print("\n" + build_context(hits)[0])

print(f"\n{total} questions | page completion: {'on' if complete else 'off'} | "
      f"gold page retrieved: {page_hits} | evidence text in context: {evidence_hits}")