import sys
import chromadb
from src.project.retriever import DB_DIR, Retriever, detect_years, detect_basis

sys.stdout.reconfigure(encoding="utf-8")
print("DB_DIR:", DB_DIR, "| exists:", DB_DIR.exists())

client = chromadb.PersistentClient(path=str(DB_DIR))
for c in client.list_collections():
    name = getattr(c, "name", c)
    col = client.get_collection(name)
    print(f"collection {name!r}: {col.count()} items")
    for y in ("2023-24", "2024-25", "2025-26"):
        got = col.get(where={"$and": [{"fiscal_year": y}, {"basis": "consolidated"}]}, limit=1)
        print(f"  {y} consolidated sample ids:", got["ids"])

q = "What was the consolidated profit after tax in FY25?"
print("detect_years:", detect_years(q), "| detect_basis:", detect_basis(q))
r = Retriever()
print("raw search, no filter:", len(r.store.similarity_search(q, k=3)), "hits")
print("retrieve():", len(r.retrieve(q)), "hits")