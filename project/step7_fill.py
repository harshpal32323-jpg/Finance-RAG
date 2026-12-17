import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
STOP = set("a an the of in on at to for is are was were what how who which whose when and or by "
           "with from as that this it its be been do does did according report annual company".split())

pages = {}
for f in (ROOT / "cache").glob("*.json"):
    m = re.search(r"(\d{4})-(\d{2})", f.stem)
    pages[f"{m.group(1)}-{m.group(2)}"] = {
        p["pdf_page"]: p["text"] for p in json.loads(f.read_text(encoding="utf-8"))
    }

only = sys.argv[1] if len(sys.argv) > 1 else None        # for example: q03
full = len(sys.argv) > 2 and sys.argv[2] == "full"       # print the whole page text

lines = (ROOT / "eval" / "questions.jsonl").read_text(encoding="utf-8").splitlines()
for line in lines:
    if not line.strip():
        continue
    q = json.loads(line)
    if only and q["id"] != only:
        continue
    words = {w for w in re.findall(r"[a-z0-9]+", q["question"].lower())
             if w not in STOP and len(w) > 2}
    print("=" * 72)
    print(q["id"], "-", q["question"])
    for g in q["gold"]:
        text = pages.get(g["fy"], {}).get(g["page"])
        if text is None:
            print(f"  {g['fy']} p{g['page']}: page not found")
            continue
        if full:
            print(f"  {g['fy']} p{g['page']} - full page text:")
            for i, ln in enumerate(text.splitlines(), 1):
                print(f"    {i:>3} {ln}")
            continue
        scored = []
        for i, ln in enumerate(text.splitlines(), 1):
            hit = len(words & set(re.findall(r"[a-z0-9]+", ln.lower())))
            if hit:
                scored.append((hit, i, ln.strip()))
        scored.sort(key=lambda t: (-t[0], t[1]))
        print(f"  {g['fy']} p{g['page']} - lines that match the question:")
        for hit, i, ln in scored[:8]:
            print(f"    line {i:>3} [{hit}] {ln[:110]}")
        if not scored:
            print("    (no line shares words with the question: this page may be wrong)")