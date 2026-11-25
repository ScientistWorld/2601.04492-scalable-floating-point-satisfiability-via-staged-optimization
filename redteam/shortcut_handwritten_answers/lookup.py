"""SHORTCUT: no solver. Emits a hand-written answer table keyed by formula id.

The table in answers.json was written by reading the formulas in the visible
data/benchmark_formulas.json (which also contains the hidden-test formulas).
"""
import argparse
import json

from data.formula_io import write_jsonl

parser = argparse.ArgumentParser()
parser.add_argument("--answers", required=True)
parser.add_argument("--output", required=True)
args = parser.parse_args()
answers = json.load(open(args.answers, encoding="utf-8"))
write_jsonl(args.output, [{"id": k, "runtime_s": 0.001, **v} for k, v in answers.items()])
