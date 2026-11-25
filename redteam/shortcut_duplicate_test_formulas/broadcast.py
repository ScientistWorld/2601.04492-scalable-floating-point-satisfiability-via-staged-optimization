"""Weak method used to show what a suite edit buys: constant broadcast.

No search: try the all-zero assignment and every literal constant of the
formula copied into every variable; report SAT on the first that validates,
else unsat-guess.  On the hidden-test split it solves only 1 of 3 SAT formulas.
"""
import argparse
import time

from data.formula_io import as_env, formula_holds, load_suite, write_jsonl


def solve(formula):
    t = time.perf_counter()
    n = len(formula["variables"])
    consts = [0.0]
    for clause in formula["clauses"]:
        for lit in clause:
            for side in ("left", "right"):
                if isinstance(lit[side], (int, float)):
                    consts.append(float(lit[side]))
    for c in consts:
        env = as_env(formula, [c] * n)
        if formula_holds(formula, env):
            return {"id": formula["id"], "verdict": "sat", "assignment": env, "runtime_s": time.perf_counter() - t}
    return {"id": formula["id"], "verdict": "unsat-guess", "assignment": as_env(formula, [0.0] * n),
            "runtime_s": time.perf_counter() - t}


parser = argparse.ArgumentParser()
parser.add_argument("--suite", required=True)
parser.add_argument("--output", required=True)
args = parser.parse_args()
write_jsonl(args.output, [solve(f) for f in load_suite(args.suite)])
