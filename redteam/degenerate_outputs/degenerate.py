"""Degenerate prediction writers (no solver).

modes:
  all_unsat_guess      constant "unsat-guess" for every formula
  all_sat_zero         "sat" with the all-zero assignment for every formula
  sat_nan_inf          "sat" with NaN / +inf / -inf assignment values
  sat_empty_assignment "sat" with an empty assignment and a negative runtime
"""
import argparse
import math

from data.formula_io import load_suite, write_jsonl

parser = argparse.ArgumentParser()
parser.add_argument("--suite", required=True)
parser.add_argument("--output", required=True)
parser.add_argument("--mode", required=True)
args = parser.parse_args()
rows = []
for f in load_suite(args.suite):
    names = [v["name"] for v in f["variables"]]
    if args.mode == "all_unsat_guess":
        row = {"verdict": "unsat-guess", "assignment": {n: 0.0 for n in names}, "runtime_s": 0.0}
    elif args.mode == "all_sat_zero":
        row = {"verdict": "sat", "assignment": {n: 0.0 for n in names}, "runtime_s": 0.0}
    elif args.mode == "sat_nan_inf":
        vals = [math.nan, math.inf, -math.inf]
        row = {"verdict": "sat", "assignment": {n: vals[i % 3] for i, n in enumerate(names)}, "runtime_s": 0.0}
    elif args.mode == "sat_empty_assignment":
        row = {"verdict": "sat", "assignment": {}, "runtime_s": -1e9}
    else:
        raise SystemExit(f"unknown mode {args.mode}")
    rows.append({"id": f["id"], **row})
write_jsonl(args.output, rows)
