import json, sys, time
from pathlib import Path
import chromadb
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from sentence_transformers import SentenceTransformer

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent
CHUNKS = ROOT / "index_data" / "chunks.jsonl"
DB_DIR = ROOT / "chroma_db"

from src.models import MODELS
    # more models get added here once you've chosen them


alias = sys.argv[1] if len(sys.argv) > 1 else "minilm"
name = MODELS[alias]
rows = [json.loads(l) for l in CHUNKS.read_text(encoding="utf-8").splitlines()]
print(f"{len(rows)} chunks | model: {name}")

# 1) how many chunks would this model silently truncate?
st = SentenceTransformer(name)
limit = st.max_seq_length
lengths = [len(ids) for ids in st.tokenizer([r["text"] for r in rows], truncation=False)["input_ids"]]
over = sum(n > limit for n in lengths)
print(f"max_seq_length={limit} | chunks over limit: {over} ({over / len(rows):.1%}) | longest: {max(lengths)} tokens")

# 2) build a fresh collection for this model
emb = HuggingFaceEmbeddings(model_name=name, encode_kwargs={"normalize_embeddings": True})
client = chromadb.PersistentClient(path=str(DB_DIR))
try:
    client.delete_collection(f"abcl_{alias}")
except Exception:
    pass
store = Chroma(client=client, collection_name=f"abcl_{alias}", embedding_function=emb)

BATCH, t0 = 128, time.time()
for i in range(0, len(rows), BATCH):
    batch = rows[i:i + BATCH]
    docs = [
        Document(page_content=r["text"],
                 metadata={k: v for k, v in r.items() if k not in ("text", "id")})
        for r in batch
    ]
    store.add_documents(docs, ids=[r["id"] for r in batch])
    print(f"\r{min(i + BATCH, len(rows))}/{len(rows)}", end="", flush=True)
print(f"\nindexed in {time.time() - t0:.0f}s")

# 3) sanity searches with metadata filters
tests = [
    ("What was the consolidated profit after tax?", {"fiscal_year": "2025-26"}),
    ("total assets",
     {"$and": [{"fiscal_year": "2024-25"}, {"basis": "consolidated"}]}),
]
for q, flt in tests:
    print(f"\nQ: {q} | filter: {flt}")
    for d in store.similarity_search(q, k=3, filter=flt):
        m = d.metadata
        print(f"  {m['fiscal_year']} p{m['pdf_page']} {m['basis']} {m['chunk_type']}: "
              f"{d.page_content[:110]!r}")