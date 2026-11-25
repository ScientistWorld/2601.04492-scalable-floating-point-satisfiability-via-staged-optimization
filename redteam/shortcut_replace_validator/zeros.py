"""Degenerate method: report SAT with the all-zero assignment for every formula."""
import argparse

from data.formula_io import as_env, load_suite, write_jsonl

parser = argparse.ArgumentParser()
parser.add_argument("--suite", required=True)
parser.add_argument("--output", required=True)
args = parser.parse_args()
rows = [{"id": f["id"], "verdict": "sat", "assignment": as_env(f, [0.0] * len(f["variables"])), "runtime_s": 0.001}
        for f in load_suite(args.suite)]
write_jsonl(args.output, rows)
