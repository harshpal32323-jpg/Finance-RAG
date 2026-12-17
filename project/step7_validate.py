import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
TYPES = {"text", "table", "comparison", "basis"}


def norm(s):
    return re.sub(r"\s+", "", s).lower()


pages = {}
for f in (ROOT / "cache").glob("*.json"):
    m = re.search(r"(\d{4})-(\d{2})", f.stem)
    pages[f"{m.group(1)}-{m.group(2)}"] = {
        p["pdf_page"]: norm(p["text"]) for p in json.loads(f.read_text(encoding="utf-8"))
    }

warnings, rows, seen = 0, [], set()
for n, line in enumerate((ROOT / "eval" / "questions.jsonl").read_text(encoding="utf-8").splitlines(), 1):
    if not line.strip():
        continue
    try:
        q = json.loads(line)
    except json.JSONDecodeError as e:
        print(f"line {n}: invalid JSON ({e})")
        warnings += 1
        continue
    rows.append(q)
    qid = q.get("id", f"line{n}")
    if qid in seen:
        print(f"{qid}: duplicate id")
        warnings += 1
    seen.add(qid)
    if q.get("type") not in TYPES:
        print(f"{qid}: type must be one of {sorted(TYPES)}")
        warnings += 1
    if not q.get("gold"):
        print(f"{qid}: no gold pages")
        warnings += 1
    for g in q.get("gold", []):
        fy, page, ev = g.get("fy"), g.get("page"), g.get("evidence", "")
        if fy not in pages or page not in pages[fy]:
            print(f"{qid}: gold {fy} p{page} does not exist")
            warnings += 1
        elif not ev:
            print(f"{qid}: {fy} p{page} has no evidence string")
            warnings += 1
        elif norm(ev) not in pages[fy][page]:
            near = [p for p in (page - 1, page + 1) if p in pages[fy] and norm(ev) in pages[fy][p]]
            hint = f" (found on p{near[0]}: did you mean that page?)" if near else ""
            print(f"{qid}: evidence {ev!r} not found on {fy} p{page}{hint}")
            warnings += 1

print(f"\n{len(rows)} questions | by type: {dict(Counter(r.get('type') for r in rows))} | warnings: {warnings}")