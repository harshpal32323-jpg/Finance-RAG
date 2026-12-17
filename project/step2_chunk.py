import json, random, re
from collections import Counter, defaultdict
from pathlib import Path
from langchain_text_splitters import RecursiveCharacterTextSplitter

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "cache"
OUT = ROOT / "index_data"
OUT.mkdir(exist_ok=True)

MIN_CHARS = 100            # skip covers, dividers, blank pages
TEXT_CHUNK, TEXT_OVERLAP = 800, 120
TABLE_BODY_CHARS = 500     # small on purpose: numbers tokenise heavily
HEADER_LINES = 6           # header context repeated in every table chunk
BANNER = {"CORPORATE STATUTORY FINANCIAL", "OVERVIEW REPORTS STATEMENTS"}
UNIT = re.compile(r"₹\s*(crore|lakh|million|billion)", re.I)

def is_num(tok):
    return bool(re.fullmatch(r"\(?-?\d[\d,]*(?:\.\d+)?\)?%?", tok))

def numeric_line(line):
    return sum(is_num(t) for t in line.split()) >= 2


def clean_lines(text):
    text = text.replace("`", "₹").replace("\u00ad", "")
    text = re.sub(r"\(J\s*(?=crore\b|lakh\b|million\b|billion\b)", "(₹ ", text, flags=re.I)
    text = re.sub(r"(\d)\s+,(\d{3})", r"\1,\2", text)          # "1 ,004" -> "1,004"
    lines = [re.sub(r"[ \t]+", " ", l).strip() for l in text.splitlines()]
    return [l for l in lines if l and l not in BANNER]

def fiscal_year(stem):
    m = re.search(r"(\d{4})-(\d{2})", stem)
    return f"{m.group(1)}-{m.group(2)}"

def detect_basis(head):
    head = head.lower()
    c, s = "consolidated" in head, "standalone" in head
    if c and not s: return "consolidated"
    if s and not c: return "standalone"
    return "unspecified"        # ChromaDB metadata cannot hold None

def detect_unit(text):
    m = UNIT.search(text)
    return f"₹ {m.group(1).lower()}" if m else "unspecified"

def find_bounds(pages):
    """PDF pages where the standalone and consolidated statements begin (audit report pages)."""
    def first(word):
        for p in pages:
            if p["pdf_page"] < 100:
                continue
            head = p["text"][:600].lower()
            if "independent auditor" in head and word in head:
                return p["pdf_page"]
        return None
    s, c = first("standalone"), first("consolidated")
    return (s, c) if s and c and s < c else (None, None)

def page_basis(bounds, page_no, head):
    s, c = bounds
    if s and c:
        if s <= page_no < c:
            return "standalone", "financial_statements"
        if page_no >= c:
            return "consolidated", "financial_statements"
    return detect_basis(head), "report"

splitter = RecursiveCharacterTextSplitter(chunk_size=TEXT_CHUNK, chunk_overlap=TEXT_OVERLAP)

def table_chunks(lines):
    header, body = lines[:HEADER_LINES], lines[HEADER_LINES:]
    chunks, cur, size = [], [], 0
    for line in body:
        if size + len(line) > TABLE_BODY_CHARS and cur:
            chunks.append("\n".join(header + cur))
            cur, size = [], 0
        cur.append(line)
        size += len(line) + 1
    if cur:
        chunks.append("\n".join(header + cur))
    return chunks or ["\n".join(header)]

chunks = []
for f in sorted(CACHE.glob("*.json")):
    fy = fiscal_year(f.stem)
    pages = json.loads(f.read_text(encoding="utf-8"))
    bounds = find_bounds(pages)
    print(f"{fy}: standalone statements start p{bounds[0]}, consolidated start p{bounds[1]}")
    for p in pages:
        if len(p["text"].strip()) < MIN_CHARS:
            continue
        lines = clean_lines(p["text"])
        if not lines:
            continue
        is_table = len(lines) >= 10 and sum(map(numeric_line, lines)) / len(lines) >= 0.4
        pieces = table_chunks(lines) if is_table else splitter.split_text("\n".join(lines))
        basis, part = page_basis(bounds, p["pdf_page"], " ".join(lines[:8]))
        meta = {
            "fiscal_year": fy, "source_file": f.stem,
            "pdf_page": p["pdf_page"], "page_label": p["label"],
            "section": lines[0][:80],
            "basis": basis, "part": part,
            "unit": detect_unit("\n".join(lines[:15])),
            "chunk_type": "table" if is_table else "text",
        }
        for i, piece in enumerate(pieces):
            chunks.append({"id": f"{fy}-p{p['pdf_page']}-c{i}", **meta, "text": piece})

with open(OUT / "chunks.jsonl", "w", encoding="utf-8") as fh:
    for c in chunks:
        fh.write(json.dumps(c, ensure_ascii=False) + "\n")

# ---------- report ----------
print("TOTAL CHUNKS:", len(chunks))
for fy in sorted({c["fiscal_year"] for c in chunks}):
    cs = [c for c in chunks if c["fiscal_year"] == fy]
    types = Counter(c["chunk_type"] for c in cs)
    avg = sum(len(c["text"]) for c in cs) // len(cs)
    print(f"{fy}: {len(cs)} chunks | {dict(types)} | avg {avg} chars | "
          f"units {dict(Counter(c['unit'] for c in cs))}")

spans = defaultdict(set)
for c in chunks:
    spans[(c["fiscal_year"], c["basis"])].add(c["pdf_page"])
print("\nBasis coverage (pages tagged, PDF page range):")
for (fy, b), pg in sorted(spans.items()):
    print(f"  {fy} {b:13s} {len(pg):4d} pages, {min(pg)}-{max(pg)}")

random.seed(1)
for kind in ("text", "table"):
    pool = [c for c in chunks if c["chunk_type"] == kind and c["fiscal_year"] == "2025-26"]
    c = random.choice(pool)
    print(f"\n--- sample {kind} chunk {c['id']} | basis={c['basis']} | unit={c['unit']} ---")
    print(c["text"])
