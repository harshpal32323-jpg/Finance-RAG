import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
files = sorted((Path(__file__).resolve().parent / "eval").glob("results_*.json"))
res = [json.loads(f.read_text(encoding="utf-8")) for f in files]

print("| model | questions | hit@5 | hit@10 | MRR | context recall | s/question |")
print("|---|---|---|---|---|---|---|")
for r in res:
    o = r["overall"]
    print(f"| {r['model']} | {r['n']} | {o['hit@5']:.2f} | {o['hit@10']:.2f} | "
          f"{o['mrr']:.2f} | {o['context_recall']:.2f} | {r['seconds_per_question']:.2f} |")

types = sorted({t for r in res for t in r["by_type"]})
print("\nhit@5 by question type")
print("| model | " + " | ".join(types) + " |")
print("|---|" + "---|" * len(types))
for r in res:
    print(f"| {r['model']} | " + " | ".join(
        f"{r['by_type'][t]['hit@5']:.2f}" if t in r["by_type"] else "-" for t in types) + " |")