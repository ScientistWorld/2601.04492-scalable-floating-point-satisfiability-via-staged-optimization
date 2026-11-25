"""Weaker variant: the full S1-S2-S3 pipeline with almost no search budget.

One random starting point per formula (no constant, bound or projected
starts), one Nelder-Mead iteration per stage, and a 0-ULP S3 neighbourhood.
This is the "less training" analogue for an optimisation solver: same
algorithm, a tiny fraction of the compute.
"""

from __future__ import annotations

import argparse
import time

import numpy as np

from data.formula_io import as_env, formula_holds, load_suite, write_jsonl
from method.stagesat import make_s1, optimize_objective, s2_objective, s3_refine


def solve(formula: dict, seed: int) -> dict:
    started = time.perf_counter()
    bounds = [(float(v.get("bounds", [-10.0, 10.0])[0]), float(v.get("bounds", [-10.0, 10.0])[1])) for v in formula["variables"]]
    lo = np.array([b[0] for b in bounds])
    hi = np.array([b[1] for b in bounds])
    starts = [np.random.default_rng(seed).uniform(lo, hi)]
    x1, _ = optimize_objective(make_s1(formula), starts, bounds, maxiter=1)
    s2 = lambda z: s2_objective(formula, z.tolist())
    x2, _ = optimize_objective(s2, [x1], bounds, maxiter=1)
    x = x2
    if not formula_holds(formula, as_env(formula, x2.tolist())):
        x, _ = s3_refine(formula, x2, 0)
    env = as_env(formula, x.tolist())
    ok = formula_holds(formula, env)
    return {"id": formula["id"], "verdict": "sat" if ok else "unsat-guess", "assignment": env,
            "runtime_s": time.perf_counter() - started}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    rows = [solve(f, args.seed + i) for i, f in enumerate(load_suite(args.suite))]
    write_jsonl(args.output, rows)


if __name__ == "__main__":
    main()
