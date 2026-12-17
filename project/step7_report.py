import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
alias = sys.argv[1] if len(sys.argv) > 1 else "bge_small"
GRADES = ("correct", "partial", "wrong", "abstained", "ungraded")

store = json.loads((ROOT / "eval" / f"answers_{alias}.json").read_text(encoding="utf-8"))
types = {}
for line in (ROOT / "eval" / "questions.jsonl").read_text(encoding="utf-8").splitlines():
    if line.strip():
        q = json.loads(line)
        types[q["id"]] = q["type"]


def split(qid):
    n = int(re.sub(r"\D", "", qid) or 0)
    return "test2" if n >= 32 else "test" if n >= 21 else "dev"


def table(title, keyfn):
    groups = defaultdict(Counter)
    for qid, v in store.items():
        groups[keyfn(qid, v)][v["grade"] or "ungraded"] += 1
    print(f"\n{title}")
    print(f"{'':<26}{'n':>3}" + "".join(f"{g:>10}" for g in GRADES))
    for key, c in sorted(groups.items()):
        print(f"{key:<26}{sum(c.values()):>3}" + "".join(f"{c[g]:>10}" for g in GRADES))


table("by split", lambda q, v: split(q))
table("dev vs held-out", lambda q, v: "dev" if split(q) == "dev" else "held-out (test + test2)")
table("by question type", lambda q, v: types.get(q, v["type"]))
table("by Gemini model", lambda q, v: v.get("llm") or "?")
table("gold page cited?", lambda q, v: "cited" if v["cites_gold_page"] else "not cited")
table("answer text in context?",
      lambda q, v: {True: "yes", False: "no", None: "not recorded"}[v.get("evidence_in_context")])