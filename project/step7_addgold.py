import json
import sys
from pathlib import Path

PATH = Path(__file__).resolve().parent / "eval" / "questions.jsonl"
if len(sys.argv) != 4:
    sys.exit("usage: uv run python step7_addgold.py <question id> <fiscal year> <pdf page>")
qid, fy, page = sys.argv[1], sys.argv[2], int(sys.argv[3])

rows = [json.loads(l) for l in PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
for r in rows:
    if r["id"] == qid and not any(g["fy"] == fy and g["page"] == page for g in r["gold"]):
        r["gold"].append({"fy": fy, "page": page, "evidence": r["gold"][0]["evidence"]})
    if r["id"] == qid:
        print(qid, "gold is now", [(g["fy"], g["page"]) for g in r["gold"]])
PATH.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")