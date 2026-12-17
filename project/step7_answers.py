import json
import os
import re
import sys
from pathlib import Path

from src.generator import Generator
from src.project.retriever import Retriever

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent
args = sys.argv[1:]
mode = args[0] if args else ""
alias = args[1] if len(args) > 1 else ""
if mode not in ("generate", "grade") or not alias:
    sys.exit("usage: uv run python step7_answers.py generate|grade <embedding model> [heldout]")

qpath = ROOT / "eval" / "questions.jsonl"
apath = ROOT / "eval" / f"answers_{alias}.json"
rows = [json.loads(l) for l in qpath.read_text(encoding="utf-8").splitlines() if l.strip()]
if "heldout" in args:
    rows = [r for r in rows if int(re.sub(r"\D", "", r["id"]) or 0) >= 21]
store = json.loads(apath.read_text(encoding="utf-8")) if apath.exists() else {}


def norm(s):
    return re.sub(r"\s+", "", s).lower()


def save():
    apath.write_text(json.dumps(store, ensure_ascii=False, indent=1), encoding="utf-8")


def summary():
    vs = list(store.values())
    if not vs:
        return
    by_model = {}
    for v in vs:
        by_model[v.get("llm") or "?"] = by_model.get(v.get("llm") or "?", 0) + 1
    print(f"\nanswers: {len(vs)} | by Gemini model: {by_model}")
    print("answer has a citation :", f"{sum(v['has_citation'] for v in vs)}/{len(vs)}")
    print("all citations valid   :", f"{sum(not v['invalid_citations'] for v in vs)}/{len(vs)}")
    print("cites the gold page   :", f"{sum(v['cites_gold_page'] for v in vs)}/{len(vs)}")
    graded = [v for v in vs if v["grade"]]
    for g in ("correct", "partial", "wrong", "abstained"):
        print(f"graded {g:<9}      : {sum(v['grade'] == g for v in graded)} of {len(graded)}")


if mode == "generate":
    retriever, gen = Retriever(alias, expand_contd=True), Generator()   # the shipped configuration
    for q in rows:
        if q["id"] in store:
            continue
        hits = retriever.retrieve(q["question"], rewrite=False)
        try:
            ans = gen.answer(q["question"], hits)
        except Exception as e:
            print(f"stopped at {q['id']}: {type(e).__name__}: {str(e)[:200]}. Rerun to resume.")
            break
        gold = {(g["fy"], g["page"]) for g in q["gold"]}
        evidence = [norm(g["evidence"]) for g in q["gold"] if g.get("evidence") and g["evidence"] != "FILL"]
        cited = {(ans.sources[n]["fiscal_year"], ans.sources[n]["pdf_page"]) for n in ans.cited}
        store[q["id"]] = {
            "type": q["type"], "question": q["question"], "expected": q.get("answer", ""),
            "answer": ans.text, "llm": os.environ.get("GEMINI_MODEL"),
            "has_citation": bool(ans.cited), "invalid_citations": ans.invalid,
            "cites_gold_page": bool(gold & cited),
            "evidence_in_context": any(e in norm(t) for t in ans.texts.values() for e in evidence),
            "grade": None,
        }
        save()
        print(f"{q['id']} done | cited {sorted(cited)} | gold {sorted(gold)}")
else:
    for key, v in store.items():
        if "heldout" in args and int(re.sub(r"\D", "", key) or 0) < 21:
               continue
        if v["grade"] is not None:
            continue
        print("\n" + "=" * 72)
        print(f"{key} [{v['type']}] {v['question']}")
        print(f"EXPECTED: {v['expected']}")
        print(f"ANSWER  : {v['answer']}")
        while True:
            g = input("grade [c]orrect / [p]artial / [w]rong / [a]bstained / [s]kip / [q]uit: ").strip().lower()
            if g in ("c", "p", "w", "a", "s", "q"):
                break
        if g == "q":
            break
        if g != "s":
            v["grade"] = {"c": "correct", "p": "partial", "w": "wrong", "a": "abstained"}[g]
            save()

summary()