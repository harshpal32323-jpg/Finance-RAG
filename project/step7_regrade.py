import json
import sys
from pathlib import Path

PATH = Path(__file__).resolve().parent / "eval" / "answers_bge_small.json"
GRADES = ("correct", "partial", "wrong", "abstained")
pairs = sys.argv[1:]
if not pairs or len(pairs) % 2 or any(g not in GRADES for g in pairs[1::2]):
    sys.exit("usage: uv run python step7_regrade.py q21 wrong q32 partial ...  (correct, partial, wrong, abstained)")

store = json.loads(PATH.read_text(encoding="utf-8"))
for qid, grade in zip(pairs[0::2], pairs[1::2]):
    if qid not in store:
        print(f"{qid}: no such answer")
        continue
    print(f"{qid}: {store[qid]['grade']} -> {grade}")
    store[qid]["grade"] = grade
PATH.write_text(json.dumps(store, ensure_ascii=False, indent=1), encoding="utf-8")