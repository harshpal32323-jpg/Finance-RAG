import datetime
import hashlib
from pathlib import Path

import src.project.retriever as R

ROOT = Path(__file__).resolve().parent
files = {
    "retriever.py": ROOT / "src" / "project" / "retriever.py",
    "chunks.jsonl": ROOT / "index_data" / "chunks.jsonl",
    "development questions (q01-q20)": ROOT / "eval" / "questions.jsonl",
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


lines = ["# Retriever freeze", "",
         f"Frozen at: {datetime.datetime.now():%Y-%m-%d %H:%M}", "",
         "Questions q21 and later were written after this point and form the held-out test set.", "",
         "| file | sha256 (first 16 characters) |", "|---|---|"]
lines += [f"| {name} | {sha(p)} |" for name, p in files.items()]
lines += ["", "Hybrid constants:",
          f"- RRF_K = {R.RRF_K}", f"- UNSPECIFIED_WEIGHT = {R.UNSPECIFIED_WEIGHT}",
          f"- BIGRAM_WEIGHT = {R.BIGRAM_WEIGHT}", f"- NARRATIVE_K_NO_BASIS = {R.NARRATIVE_K_NO_BASIS}"]
(ROOT / "eval" / "FREEZE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("written: eval/FREEZE.md")