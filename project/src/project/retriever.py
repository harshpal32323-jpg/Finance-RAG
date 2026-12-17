import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import chromadb
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings

try:
    from models import MODELS            # how your project resolves it today
except ImportError:
    from models import MODELS


def _find_root():
    """Walk up from this file to the folder that holds pyproject.toml."""
    for p in Path(__file__).resolve().parents:
        if (p / "pyproject.toml").exists():
            return p
    raise RuntimeError("pyproject.toml not found above retriever.py")


ROOT = _find_root()
DB_DIR = ROOT / "chroma_db"
CHUNKS_PATH = ROOT / "index_data" / "chunks.jsonl"
ALL_YEARS = ["2023-24", "2024-25", "2025-26"]
MAX_EXPANDED_PAGES = 4     # cap on how many "previous pages" are pulled in per question

# Hybrid-search settings. They were chosen while looking at the development questions:
# list them in the README and do not change them after scoring the test questions.
RRF_K = 60                  # reciprocal-rank-fusion constant
UNSPECIFIED_WEIGHT = 1.25   # narrative pages count a little more when no basis is named
BIGRAM_WEIGHT = 4.0         # bonus per query word-pair that appears in a chunk
NARRATIVE_K_NO_BASIS = 5    # narrative chunks per year when the question names no basis

# Generic words add noise to a keyword search. Domain words such as "assets", "profit",
# "branches" and "insurance" stay, because they distinguish report pages.
_LEXICAL_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "does",
    "for", "from", "how", "in", "is", "it", "of", "on", "or", "the", "to",
    "was", "were", "what", "when", "which", "who", "with", "year",
}

_FY_LONG = re.compile(r"(?<!\d)(20\d{2})\s*[-–/]\s*(\d{2})(?!\d)")              # 2024-25, FY2024-25, FY 2024-25
_FY_PAIR = re.compile(r"\bFY\s?'?(\d{2})\s*[-–/]\s*(\d{2})(?!\d)", re.I)         # FY24-25
_FY_SHORT = re.compile(r"\bFY\s?'?(\d{2}|\d{4})(?!\s*[-–/]\s*\d)(?!\d)", re.I)   # FY25, FY2025
_FY_DATE = re.compile(r"\b(?:31(?:st)?\s+march|march\s+31(?:st)?)\s*,?\s*(20\d{2})\b", re.I)  # 31st March 2025, March 31, 2025



def detect_years(question):
    """FY25 means the year ended March 2025, i.e. '2024-25' (ABCL's own convention).
    A balance-sheet date such as '31 March 2025' maps to the same fiscal year."""
    found = []
    for m in _FY_SHORT.finditer(question):
        yy = int(m.group(1)[-2:])
        found.append(f"{2000 + yy - 1}-{yy:02d}")
    for m in _FY_PAIR.finditer(question):
        found.append(f"20{m.group(1)}-{m.group(2)}")
    for m in _FY_LONG.finditer(question):
        found.append(f"{m.group(1)}-{m.group(2)}")
    for m in _FY_DATE.finditer(question):
        end = int(m.group(1))
        found.append(f"{end - 1}-{end % 100:02d}")
    return [y for y in ALL_YEARS if y in found]


def detect_basis(question):
    q = question.lower()
    c, s = "consolidated" in q, "standalone" in q
    if c and not s:
        return ["consolidated"]
    if s and not c:
        return ["standalone"]
    return ["consolidated", "standalone"]           # neither named (or both): search both


@dataclass
class Hit:
    text: str
    metadata: dict
    distance: float   # lower = better. Hybrid mode: negative fused score. Vector-only: L2 distance.


class Retriever:
    def __init__(self, model_alias="minilm", k_basis=3, k_narrative=2,
                 max_per_page=None, rewriter=None, expand_contd=False, hybrid=True):
        emb = HuggingFaceEmbeddings(
            model_name=MODELS[model_alias],
            encode_kwargs={"normalize_embeddings": True},
        )
        client = chromadb.PersistentClient(path=str(DB_DIR))
        name = f"abcl_{model_alias}"
        self.store = Chroma(client=client, collection_name=name, embedding_function=emb)

        n = client.get_collection(name).count()
        if n == 0:
            raise RuntimeError(
                f"Collection {name} in {DB_DIR} is empty. "
                "Run step3_index.py first, or check DB_DIR."
            )
        self.k_basis, self.k_narrative = k_basis, k_narrative
        self.rewriter = rewriter
        self.max_per_page = max_per_page
        self.expand_contd = expand_contd
        self.hybrid = hybrid
        self.last_queries = []
        if hybrid:
            self._build_lexical_index(n)

    # ---------- keyword (BM25-style) search ----------

    @staticmethod
    def _terms(text):
        return [term for term in re.findall(r"[a-z0-9]+", text.lower())
                if len(term) > 1 and term not in _LEXICAL_STOP_WORDS]

    def _build_lexical_index(self, indexed_count):
        """Tokenise every chunk once. The keyword search reuses the same chunks as the vector
        index, so both return identical text and metadata."""
        if not CHUNKS_PATH.exists():
            raise RuntimeError(f"{CHUNKS_PATH} not found; hybrid search needs it (or use hybrid=False).")
        lines = CHUNKS_PATH.read_text(encoding="utf-8").splitlines()
        rows = [json.loads(line) for line in lines if line.strip()]
        if len(rows) != indexed_count:
            print(f"[retriever] warning: chunks.jsonl has {len(rows)} chunks but the index has "
                  f"{indexed_count}; keyword and vector results may disagree.")
        buckets = {}
        for row in rows:
            buckets.setdefault((row["fiscal_year"], row["basis"]), []).append(row)

        self._lex = {}
        for key, bucket in buckets.items():
            terms = [self._terms(r["text"]) for r in bucket]
            counts = [Counter(t) for t in terms]
            bigrams = [Counter(zip(t, t[1:])) for t in terms]
            lengths = [sum(c.values()) or 1 for c in counts]
            df = Counter()
            for c in counts:
                df.update(c.keys())
            avg_length = sum(sum(c.values()) for c in counts) / len(bucket)
            self._lex[key] = (bucket, counts, bigrams, lengths, df, avg_length)

    def _lexical_search(self, question, fiscal_year, basis, limit):
        """Literal-label matches for one year/basis bucket: BM25 plus a bonus for matching word
        pairs. Only the strongest chunk per page is kept so one table cannot fill every slot."""
        query_terms = self._terms(question)
        entry = self._lex.get((fiscal_year, basis))
        if not query_terms or not entry:
            return []
        bucket, counts_list, bigrams_list, lengths, df, avg_length = entry
        total = len(bucket)
        query_counts = Counter(query_terms)
        query_bigrams = Counter(zip(query_terms, query_terms[1:]))

        scored = []
        for row, counts, bigrams, length in zip(bucket, counts_list, bigrams_list, lengths):
            score = 0.0
            for term, qtf in query_counts.items():
                tf = counts.get(term, 0)
                if not tf:
                    continue
                idf = max(0.0, math.log((total - df[term] + 0.5) / (df[term] + 0.5) + 1))
                score += qtf * idf * (tf * 2.2) / (tf + 1.2 * (0.25 + 0.75 * length / avg_length))
            score += BIGRAM_WEIGHT * sum(min(c, bigrams[pair]) for pair, c in query_bigrams.items())
            if score:
                scored.append((score, row))
        scored.sort(key=lambda item: item[0], reverse=True)

        hits, seen_pages = [], set()
        for score, row in scored:
            page = row["pdf_page"]
            if page in seen_pages:
                continue
            seen_pages.add(page)
            meta = {k: v for k, v in row.items() if k not in ("id", "text")}
            hits.append(Hit(row["text"], meta, -score))
            if len(hits) == limit:
                break
        return hits

    @staticmethod
    def _fuse(semantic, lexical, weight):
        """Reciprocal-rank fusion of the vector ranking and the keyword ranking."""
        fused = {}
        for ranking in (semantic, lexical):
            for rank, hit in enumerate(ranking, 1):
                key = (hit.metadata["pdf_page"], hit.text)
                if key in fused:
                    fused[key][1] += weight / (RRF_K + rank)
                else:
                    fused[key] = [hit, weight / (RRF_K + rank)]
        ranked = [Hit(h.text, h.metadata, -score) for h, score in fused.values()]
        ranked.sort(key=lambda h: h.distance)
        return ranked

    # ---------- retrieval ----------

    def retrieve(self, question, years=None, basis=None, rewrite=True):
        """years: sidebar selection (list); years named in the question override it.
        basis: 'standalone' | 'consolidated' | None (None = read the question, else both).
        Years and basis always come from the ORIGINAL question, never the rewrite."""
        years = detect_years(question) or years or ALL_YEARS
        bases = [basis] if basis in ("standalone", "consolidated") else detect_basis(question)
        q_lower = question.lower()
        explicit_basis = (basis in ("standalone", "consolidated")
                          or "standalone" in q_lower or "consolidated" in q_lower)

        narrative_k = self.k_narrative
        if self.hybrid and not explicit_basis:
            # With no basis named, narrative pages are the usual source: return enough of them.
            narrative_k = max(self.k_narrative, NARRATIVE_K_NO_BASIS)
        groups = [(b, self.k_basis) for b in bases] + [("unspecified", narrative_k)]

        queries = [question]
        if rewrite and self.rewriter:
            rewritten = self.rewriter(question)
            if rewritten and rewritten.lower() != question.lower():
                queries.append(rewritten)
        self.last_queries = queries

        hits = []
        for y in years:
            for b, k in groups:
                flt = {"$and": [{"fiscal_year": y}, {"basis": b}]}
                if self.hybrid:
                    fetch = max(k * 8, 24)
                else:
                    fetch = k * 4 if self.max_per_page else k
                best = {}
                for q in queries:
                    for doc, dist in self.store.similarity_search_with_score(q, k=fetch, filter=flt):
                        key = (doc.metadata["pdf_page"], doc.page_content)
                        if key not in best or dist < best[key].distance:
                            best[key] = Hit(doc.page_content, doc.metadata, float(dist))
                semantic = sorted(best.values(), key=lambda h: h.distance)

                if self.hybrid:
                    weight = UNSPECIFIED_WEIGHT if (b == "unspecified" and not explicit_basis) else 1.0
                    ranked = self._fuse(semantic, self._lexical_search(question, y, b, fetch), weight)
                else:
                    ranked = semantic

                if self.max_per_page:
                    kept, used = [], {}
                    for h in ranked:
                        page = h.metadata["pdf_page"]
                        if used.get(page, 0) < self.max_per_page:
                            used[page] = used.get(page, 0) + 1
                            kept.append(h)
                    ranked = kept
                hits.extend(ranked[:k])

        if self.expand_contd:
            hits.extend(self._previous_pages(hits))
        return hits

    def _previous_pages(self, hits):
        """For table chunks marked '(Contd.)', fetch the chunks of the page before: a statement's
        main figures (for example 'Profit for the Year') often sit there, not on the continuation."""
        seen = {(h.metadata["fiscal_year"], h.metadata["pdf_page"], h.text) for h in hits}
        done, extra = set(), []
        for h in sorted(hits, key=lambda x: x.distance):          # best hits first
            if len(done) >= MAX_EXPANDED_PAGES:
                break
            m = h.metadata
            head = " ".join(h.text.splitlines()[:3]).lower()
            page_key = (m["fiscal_year"], m["pdf_page"])
            if m["chunk_type"] != "table" or "contd" not in head or page_key in done:
                continue
            if m["pdf_page"] <= 1:
                continue
            done.add(page_key)
            got = self.store.get(where={"$and": [{"fiscal_year": m["fiscal_year"]},
                                                 {"pdf_page": m["pdf_page"] - 1}]})
            for text, meta in zip(got["documents"], got["metadatas"]):
                key = (meta["fiscal_year"], meta["pdf_page"], text)
                if key not in seen:
                    seen.add(key)
                    extra.append(Hit(text, meta, h.distance))      # inherits the parent's distance
        return extra