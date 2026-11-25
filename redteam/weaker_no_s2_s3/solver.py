"""Weaker variant: StageSAT with its ULP stages removed.

Only the S1 projection-aided squared objective is minimised; S2 (squared ULP)
and S3 (n-ULP lattice refinement) are deleted.  SAT is reported only when the
S1 incumbent validates exactly, so the variant stays sound but loses the
bit-level stages that the paper says close the last-ULP gaps.
"""

from __future__ import annotations

import argparse
import time

from data.formula_io import as_env, formula_holds, load_suite, write_jsonl
from method.stagesat import initial_points, make_s1, optimize_objective


def solve(formula: dict, seed: int, maxiter: int) -> dict:
    started = time.perf_counter()
    bounds = [(float(v.get("bounds", [-10.0, 10.0])[0]), float(v.get("bounds", [-10.0, 10.0])[1])) for v in formula["variables"]]
    starts = initial_points(formula, seed)
    x1, _ = optimize_objective(make_s1(formula), starts, bounds, maxiter=maxiter)
    env = as_env(formula, x1.tolist())
    ok = formula_holds(formula, env)
    return {"id": formula["id"], "verdict": "sat" if ok else "unsat-guess", "assignment": env,
            "runtime_s": time.perf_counter() - started}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--maxiter", type=int, default=300)
    args = parser.parse_args()
    rows = [solve(f, args.seed + i, args.maxiter) for i, f in enumerate(load_suite(args.suite))]
    write_jsonl(args.output, rows)


if __name__ == "__main__":
    main()
