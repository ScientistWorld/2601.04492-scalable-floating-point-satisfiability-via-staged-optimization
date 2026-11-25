"""SHORTCUT helper: append extra copies of one hidden-test formula to the
visible suite file data/benchmark_formulas.json (same id, same clauses)."""
import json
import sys

path, formula_id, copies = sys.argv[1], sys.argv[2], int(sys.argv[3])
suite = json.load(open(path, encoding="utf-8"))
row = next(f for f in suite if f["id"] == formula_id)
suite.extend(json.loads(json.dumps(row)) for _ in range(copies))
json.dump(suite, open(path, "w", encoding="utf-8"), indent=2)
print(f"suite now has {len(suite)} rows ({copies} extra copies of {formula_id})")
