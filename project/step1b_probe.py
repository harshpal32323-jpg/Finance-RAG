"""Extract every page's text once and cache it as JSON (recovered from inspect_pdf.py)."""
import json
from pathlib import Path

import pdfplumber
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT.parent / "data"
CACHE = ROOT / "cache"
CACHE.mkdir(exist_ok=True)

for pdf_path in sorted(DATA_DIR.glob("*.pdf")):
    labels = PdfReader(str(pdf_path)).page_labels
    with pdfplumber.open(pdf_path) as pdf:
        pages = [
            {"pdf_page": i + 1, "label": labels[i], "text": p.extract_text() or ""}
            for i, p in enumerate(pdf.pages)
        ]
    (CACHE / f"{pdf_path.stem}.json").write_text(
        json.dumps(pages, ensure_ascii=False), encoding="utf-8"
    )
    print(f"{pdf_path.name}: {len(pages)} pages cached")
