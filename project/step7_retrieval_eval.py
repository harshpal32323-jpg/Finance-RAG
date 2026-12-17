import json
import os
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

from src.project.retriever import Retriever

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
FIRST_TEST_ID = 21      # q21 and later are written after the retriever is frozen
FIRST_TEST2_ID =32

# usage: step7_retrieval_eval.py <model> [per-page cap] [rewrite] [adj] [semantic]
args = sys.argv[1:]
alias = args[0] if args else "minilm"
rewrite = "rewrite" in args
expand = "adj" in args
hybrid = "semantic" not in args
nums = [a for a in args[1:] if a.isdigit()]
per_page = int(nums[0]) if nums else None
label = (alias + ("" if hybrid else "+sem") + (f"+pp{per_page}" if per_page else "")
         + ("+adj" if expand else "") + ("+rw" if rewrite else ""))

rewriter = None
if rewrite:
    from src.project.rewriter import make_rewriter     # uses Gemini; answers are cached on disk
    rewriter = make_rewriter()

lines = (ROOT / "eval" / "questions.jsonl").read_text(encoding="utf-8").splitlines()
rows = [json.loads(l) for l in lines if l.strip()]
retriever = Retriever(alias, max_per_page=per_page, rewriter=rewriter,
                      expand_contd=expand, hybrid=hybrid)

by_type, by_split, everything = defaultdict(list), defaultdict(list), []
seconds, rewritten = [], 0
for q in rows:
    t0 = time.perf_counter()
    hits = sorted(retriever.retrieve(q["question"], rewrite=rewrite), key=lambda h: h.distance)
    seconds.append(time.perf_counter() - t0)
    if rewrite and len(retriever.last_queries) > 1:
        rewritten += 1
        print(f"  rewrite {q['id']}: {retriever.last_queries[-1]}")
    ranked = [(h.metadata["fiscal_year"], h.metadata["pdf_page"]) for h in hits]
    gold = {(g["fy"], g["page"]) for g in q["gold"]}
    ranked_set = set(ranked)
    gold_by_year = defaultdict(set)
    for fy, page in gold:
        gold_by_year[fy].add(page)
    first = next((i for i, p in enumerate(ranked, 1) if p in gold), None)
    m = {
        "hit@5": float(first is not None and first <= 5),
        "hit@10": float(first is not None and first <= 10),
        "mrr": 1 / first if first else 0.0,
        "context_recall": sum(any((fy, p) in ranked_set for p in pages)
                              for fy, pages in gold_by_year.items()) / len(gold_by_year),
    }
    num = int(re.sub(r"\D", "", q["id"]) or 0)
    split = "test2" if num >= FIRST_TEST2_ID else "test" if num >= FIRST_TEST_ID else "dev"
    by_type[q["type"]].append(m)
    by_split[split].append(m)
    everything.append(m)
    if first is None or first > 5:
        print(f"MISS {q['id']} [{q['type']}/{split}] {q['question'][:70]!r}")
        print(f"     gold: {sorted(gold)} | top 3: {ranked[:3]}")


def avg(ms):
    return {k: sum(m[k] for m in ms) / len(ms) for k in ms[0]}


def show(name, ms):
    print(f"{name:<12} n={len(ms):<3} " + "  ".join(f"{k}={v:.2f}" for k, v in avg(ms).items()))


print(f"\nModel: {label} | {sum(seconds) / len(seconds):.2f}s per question")
if rewrite:
    print(f"rewritten queries actually used: {rewritten} of {len(rows)}")
for t, ms in sorted(by_type.items()):
    show(t, ms)
for s in ("dev", "test", "test2"):
    if by_split[s]:
        show(f"[{s}]", by_split[s])
show("ALL", everything)

out = {
    "model": label,
    "n": len(everything),
    "seconds_per_question": sum(seconds) / len(seconds),
    "llm": os.environ.get("GEMINI_MODEL") if rewrite else None,
    "overall": avg(everything),
    "by_type": {t: avg(ms) for t, ms in by_type.items()},
    "by_split": {s: avg(ms) for s, ms in by_split.items() if ms},
}
(ROOT / "eval" / f"results_{label}.json").write_text(json.dumps(out, indent=2), encoding="utf-8")