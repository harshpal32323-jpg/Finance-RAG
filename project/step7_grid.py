import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent

# PDF page ranges of the standalone and consolidated statements (found in Step 2c)
RANGES = {
    "2023-24": {"standalone": (206, 301), "consolidated": (302, 10**6)},
    "2024-25": {"standalone": (230, 401), "consolidated": (402, 10**6)},
    "2025-26": {"standalone": (244, 425), "consolidated": (426, 10**6)},
}
labels = [a.lower() for a in sys.argv[1:]]
if not labels:
    sys.exit('usage: uv run python step7_grid.py "total income" "total equity" ...')

pages = {}
for f in (ROOT / "cache").glob("*.json"):
    m = re.search(r"(\d{4})-(\d{2})", f.stem)
    pages[f"{m.group(1)}-{m.group(2)}"] = json.loads(f.read_text(encoding="utf-8"))

for label in labels:
    print("=" * 78)
    print(label)
    for fy in sorted(RANGES):
        for basis, (lo, hi) in RANGES[fy].items():
            shown = 0
            for p in pages[fy]:
                if not lo <= p["pdf_page"] <= hi:
                    continue
                for line in p["text"].splitlines():
                    s = re.sub(r"\s+", " ", line).strip()
                    if s.lower().startswith(label) and re.search(r"\d", s):
                        print(f"  {fy} {basis:<12} p{p['pdf_page']:<4} {s[:100]}")
                        shown += 1
                        break
                if shown >= 3:
                    break