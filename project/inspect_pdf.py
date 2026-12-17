# NEW START

from http import client
import os
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI 
from langchain_huggingface import HuggingFaceEmbeddings
from google import genai 

load_dotenv()

#client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

#for m in client.models.list():
#    print(m.name, "_", m.display_name)

llm = ChatGoogleGenerativeAI(model= "gemini-3.1-flash-lite")
print("LLM:", llm.invoke("Reply with the single word: ready").content)

emb = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
print("Embedding dims:", len(emb.embed_query("revenue growth")))

#Step 1: inspect the PDFs

from pathlib import Path
import pdfplumber
from pypdf import PdfReader

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
LOW_TEXT_CHARS = 100      # a page with fewer characters than this is suspicious
TABLE_SAMPLE_EVERY = 5    # check every 5th page for tables (faster)

for pdf_path in sorted(DATA_DIR.glob("*.pdf")):
    print("=" * 70)
    print(pdf_path.name)

    labels = PdfReader(str(pdf_path)).page_labels
    low_text_pages, table_hits, sampled = [], 0, 0

    with pdfplumber.open(pdf_path) as pdf:
        print("total pages:", len(pdf.pages))
        print("first 3 page labels:", labels[:3], "| labels at pages 20-22:", labels[19:22])
        print("page 1 preview:", (pdf.pages[0].extract_text() or "")[:200].replace("\n", " | "))

        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            if len(text.strip()) < LOW_TEXT_CHARS:
                low_text_pages.append(i + 1)
            if i % TABLE_SAMPLE_EVERY == 0:
                sampled += 1
                if page.find_tables():
                    table_hits += 1

    print("pages with almost no text:", len(low_text_pages), low_text_pages[:25])
    print(f"table check: {table_hits} of {sampled} sampled pages contain tables")

#Step 1b: cache the text and probe the problem areas

import json, re
from pathlib import Path
import pdfplumber
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT.parent / "data"
CACHE = ROOT / "cache"
CACHE.mkdir(exist_ok=True)

TRIPLE = re.compile(r"\b([A-Za-z])\1\1\b")   # tokens like "ttt", "hhh"
KEYS = ["balance sheet", "statement of profit and loss", "management discussion"]

def to_md(rows, limit=20):
    return "\n".join(
        "| " + " | ".join((c or "").replace("\n", " ").strip() for c in r) + " |"
        for r in rows[:limit]
    )

for pdf_path in sorted(DATA_DIR.glob("*.pdf")):
    print("=" * 70)
    print(pdf_path.name)
    labels = PdfReader(str(pdf_path)).page_labels

    with pdfplumber.open(pdf_path) as pdf:
        pages = [
            {"pdf_page": i + 1, "label": labels[i], "text": p.extract_text() or ""}
            for i, p in enumerate(pdf.pages)
        ]
        (CACHE / f"{pdf_path.stem}.json").write_text(
            json.dumps(pages, ensure_ascii=False), encoding="utf-8"
        )

        # 1) repeated-glyph check
        bad = [p["pdf_page"] for p in pages if len(TRIPLE.findall(p["text"])) >= 3]
        print(f"pages with tripled-letter glitch: {len(bad)} -> first 15: {bad[:15]}")
        if bad:
            i = bad[0] - 1
            print("  raw  :", pages[i]["text"][:150].replace("\n", " | "))
            fixed = pdf.pages[i].dedupe_chars(tolerance=1).extract_text() or ""
            print("  fixed:", fixed[:150].replace("\n", " | "))

        # 2) where do the key sections sit?
        for key in KEYS:
            hits = [p for p in pages if key in p["text"].lower()]
            first = ", ".join(f'{p["pdf_page"]}(label {p["label"]})' for p in hits[:6])
            print(f'"{key}": {len(hits)} pages; first 6 -> {first}')

        # 3) one real table sample
        for p in pages:
            if "total assets" in p["text"].lower():
                tables = pdf.pages[p["pdf_page"] - 1].extract_tables()
                if tables:
                    print(f'\nTable sample from PDF page {p["pdf_page"]} (label {p["label"]}):')
                    print(to_md(tables[0]))
                    break

#Step 1c: settle the table approach

import json, re
from collections import Counter
from pathlib import Path
import pdfplumber

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT.parent / "data"
CACHE = ROOT / "cache"
TRIPLE = re.compile(r"\b([A-Za-z])\1\1\b")
SPACED_NUM = re.compile(r"\d\s,\d{3}")      # e.g. "1 ,004"

def to_md(rows, limit=10):
    return "\n".join(
        "| " + " | ".join((c or "").replace("\n", " ").strip() for c in r) + " |"
        for r in rows[:limit]
    )

def first_pages(pages, phrase, n=4):
    hits = [p for p in pages if phrase in p["text"].lower()]
    return f"{len(hits)} pages; first {n}: " + ", ".join(str(p["pdf_page"]) for p in hits[:n])

for pdf_path in sorted(DATA_DIR.glob("*.pdf")):
    pages = json.loads((CACHE / f"{pdf_path.stem}.json").read_text(encoding="utf-8"))
    print("=" * 70)
    print(pdf_path.name)

    tokens = Counter(m.group(0) for p in pages for m in TRIPLE.finditer(p["text"]))
    print("tripled tokens:", tokens.most_common(8))
    spaced = [m.group(0) for p in pages for m in SPACED_NUM.finditer(p["text"])]
    print("numbers with a space before the comma:", len(spaced), spaced[:5])
    print("pages containing a backtick:", sum("`" in p["text"] for p in pages))
    for phrase in ["standalone balance sheet", "consolidated balance sheet", "independent auditor"]:
        print(f'"{phrase}":', first_pages(pages, phrase))

    target = next(
        (p for p in pages
         if "total assets" in p["text"].lower() and "equity and liabilities" in p["text"].lower()),
        None,
    )
    if not target:
        print("no balance-sheet-like page found")
        continue
    n = target["pdf_page"]
    print(f"\nBalance-sheet-like page: PDF page {n} (label {target['label']})")
    print("--- extract_text (first 10 lines) ---")
    print("\n".join(target["text"].splitlines()[:10]))
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[n - 1]
        t = page.extract_tables({"vertical_strategy": "text", "horizontal_strategy": "text"})
        print("--- extract_tables, text strategy (first table, 10 rows) ---")
        print(to_md(t[0]) if t else "none")
        t2 = page.extract_tables()
        print("--- extract_tables, default (first table, 10 rows) ---")
        print(to_md(t2[0]) if t2 else "none")    



#step1d_doubled_check.py AAddiittyyaa BBiirrllaa CCaappiittaall ... 22002244--2255: every character is doubled

import json
import re
import sys
from pathlib import Path

import pdfplumber

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "data"


def doubled(tok):
    return len(tok) % 2 == 0 and all(tok[i] == tok[i + 1] for i in range(0, len(tok), 2))


def count(text):
    return sum(doubled(t) for t in re.findall(r"[A-Za-z]{6,}", text))


for f in sorted((ROOT / "cache").glob("*.json")):
    pages = json.loads(f.read_text(encoding="utf-8"))
    bad = [p["pdf_page"] for p in pages if count(p["text"]) >= 3]
    print(f"{f.stem}: {len(bad)} pages with doubled letters -> first 15: {bad[:15]}")
    if bad:
        with pdfplumber.open(DATA / f"{f.stem}.pdf") as pdf:
            page = pdf.pages[bad[0] - 1]
            print("  raw  :", (page.extract_text() or "")[:120].replace("\n", " | "))
            print("  fixed:", (page.dedupe_chars(tolerance=1).extract_text() or "")[:120].replace("\n", " | "))