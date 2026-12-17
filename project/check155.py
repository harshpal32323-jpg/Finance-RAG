import json
from pathlib import Path

pages = json.loads(next(Path("cache").glob("*2025-26.json")).read_text(encoding="utf-8"))
t = pages[154]["text"]                      # PDF page 155
i = t.find("Recommending")
print(t[max(0, i - 300): i + 900])