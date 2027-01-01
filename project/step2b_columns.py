"""Re-extract two-column narrative pages in reading order (left column, then right)."""
import json
import re
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT.parent / "data"
CACHE = ROOT / "cache"


def is_num(tok):
    return bool(re.fullmatch(r"\(?-?\d[\d,]*(?:\.\d+)?\)?%?", tok))   # same rule as step2_chunk.py


def numeric_ratio(text):
    lines = [l for l in text.splitlines() if l.strip()]
    if not lines:
        return 0.0
    return sum(sum(map(is_num, l.split())) >= 2 for l in lines) / len(lines)


def is_two_column(page):
    words = page.extract_words()
    n = len(words)
    if n < 80:
        return False
    x0, _, x1, _ = page.bbox
    mid = (x0 + x1) / 2
    crossing = sum(1 for w in words if w["x0"] < mid - 3 and w["x1"] > mid + 3)
    left = sum(1 for w in words if w["x1"] <= mid + 3)
    right = sum(1 for w in words if w["x0"] >= mid - 3)
    return crossing / n < 0.02 and left / n > 0.3 and right / n > 0.3


def split_columns(page):
    x0, top, x1, bottom = page.bbox
    mid = (x0 + x1) / 2
    left = page.crop((x0, top, mid, bottom)).extract_text() or ""
    right = page.crop((mid, top, x1, bottom)).extract_text() or ""
    return left + "\n" + right


for pdf_path in sorted(DATA_DIR.glob("*.pdf")):
    cache_file = CACHE / f"{pdf_path.stem}.json"
    pages = json.loads(cache_file.read_text(encoding="utf-8"))
    converted = 0
    with pdfplumber.open(pdf_path) as pdf:
        for row in pages:
            if numeric_ratio(row["text"]) >= 0.25:
                continue
            page = pdf.pages[row["pdf_page"] - 1]
            if is_two_column(page):
                row["text"] = split_columns(page)
                converted += 1
    cache_file.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    print(f"{pdf_path.name}: {converted} two-column pages re-extracted")
