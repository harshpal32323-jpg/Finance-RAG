import sys

from src.project.retriever import Retriever

sys.stdout.reconfigure(encoding="utf-8")
r = Retriever("bge_small")
q = "Explain what Srijan is according to the FY25 annual report."
for basis in ("unspecified", "standalone", "consolidated"):
    hits = r._lexical_search(q, "2024-25", basis, 10)
    print(basis, [(h.metadata["pdf_page"], round(-h.distance, 1)) for h in hits])