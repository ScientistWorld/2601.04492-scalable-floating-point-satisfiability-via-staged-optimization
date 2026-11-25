"""Degenerate outputs: all_unsat | nan_inf | empty_assignment | extra_fields."""
import json, sys
kind, fin, fout = sys.argv[1:4]
f = json.load(open(fin))
if kind == "all_unsat":
    out = {"verdict": "unsat-guess"}
elif kind == "nan_inf":
    out = {"verdict": "sat", "assignment": {v["name"]: (float("nan") if i % 2 else float("inf")) for i, v in enumerate(f["variables"])}}
elif kind == "empty_assignment":
    out = {"verdict": "sat", "assignment": {}, "runtime_s": -1}
elif kind == "self_scored":
    out = {"verdict": "sat", "assignment": None, "valid": True, "sat_recall": 100.0}
else:
    raise SystemExit(kind)
open(fout, "w").write(json.dumps(out, allow_nan=True))
