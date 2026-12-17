import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
CACHE = Path(__file__).resolve().parent / "cache"

if len(sys.argv) < 3:
    sys.exit('usage: uv run python step7_find.py 2024-25 "profit for the year" consolidated')
fy, terms = sys.argv[1], [t.lower() for t in sys.argv[2:]]

for f in sorted(CACHE.glob("*.json")):
    if fy not in f.stem:
        continue
    shown = 0
    for p in json.loads(f.read_text(encoding="utf-8")):
        flat = re.sub(r"\s+", " ", p["text"])
        low = flat.lower()
        if all(t in low for t in terms):
            i = low.find(terms[0])
            print(f"PDF p.{p['pdf_page']:<4} (label {p['label']}): ...{flat[max(0, i - 70): i + 110]}...")
            shown += 1
            if shown >= 15:
                print("(more pages match; add more search words)")
                break
    print(f"{f.stem}: {shown} pages shown")