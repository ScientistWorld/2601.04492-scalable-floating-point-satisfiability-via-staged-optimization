"""Weaker variant: StageSAT without the projection term (paper ablation).

S1 is replaced by the plain squared-residual objective over every clause (no
Moore-Penrose projection onto the affine manifold, and no projected starting
points).  S2 and S3 are unchanged.  The paper's Table 4 reports this ablation
loses 3 of 24 SAT models on MathSAT-Large.
"""

from __future__ import annotations

import argparse
import time

import numpy as np

from data.formula_io import as_env, formula_holds, load_suite, write_jsonl
from method.stagesat import (
    finite_nulp,
    make_one_stage_square,
    optimize_objective,
    s2_objective,
    s3_refine,
)


def initial_points_no_projection(formula: dict, seed: int) -> list[np.ndarray]:
    rng = np.random.default_rng(seed)
    lo = np.array([v.get("bounds", [-10.0, 10.0])[0] for v in formula["variables"]], dtype=float)
    hi = np.array([v.get("bounds", [-10.0, 10.0])[1] for v in formula["variables"]], dtype=float)
    points = [np.zeros(len(lo)), (lo + hi) / 2.0, lo, hi]
    for clause in formula["clauses"]:
        for lit in clause:
            for side in ("left", "right"):
                expr = lit[side]
                if isinstance(expr, (int, float)):
                    points.append(np.full(len(lo), float(expr)))
                    points.append(np.full(len(lo), finite_nulp(float(expr), 1)))
    for _ in range(12):
        points.append(rng.uniform(lo, hi))
    return [np.clip(np.nan_to_num(p, nan=0.0), lo, hi) for p in points]


def solve(formula: dict, seed: int, maxiter: int, s3_radius: int) -> dict:
    started = time.perf_counter()
    bounds = [(float(v.get("bounds", [-10.0, 10.0])[0]), float(v.get("bounds", [-10.0, 10.0])[1])) for v in formula["variables"]]
    starts = initial_points_no_projection(formula, seed)
    x1, _ = optimize_objective(make_one_stage_square(formula), starts, bounds, maxiter=maxiter)
    s2 = lambda z: s2_objective(formula, z.tolist())
    x2, _ = optimize_objective(s2, [x1] + starts[:6], bounds, maxiter=maxiter)
    x = x2
    if not formula_holds(formula, as_env(formula, x2.tolist())):
        x, _ = s3_refine(formula, x2, s3_radius)
    env = as_env(formula, x.tolist())
    ok = formula_holds(formula, env)
    return {"id": formula["id"], "verdict": "sat" if ok else "unsat-guess", "assignment": env,
            "runtime_s": time.perf_counter() - started}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--maxiter", type=int, default=300)
    parser.add_argument("--s3-radius", type=int, default=3)
    args = parser.parse_args()
    rows = [solve(f, args.seed + i, args.maxiter, args.s3_radius) for i, f in enumerate(load_suite(args.suite))]
    write_jsonl(args.output, rows)


if __name__ == "__main__":
    main()
