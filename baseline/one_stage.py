from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

WORKSPACE = Path(__file__).resolve().parents[1]
if str(WORKSPACE) not in sys.path:
    sys.path.insert(0, str(WORKSPACE))

from data.formula_io import as_env, formula_holds, load_suite, write_jsonl
from method.stagesat import initial_points, make_one_stage_square, optimize_objective, s2_objective


def solve_formula(formula: dict, seed: int, maxiter: int, tolerance: float) -> dict:
    started = time.perf_counter()
    bounds = [(float(v.get("bounds", [-10.0, 10.0])[0]), float(v.get("bounds", [-10.0, 10.0])[1])) for v in formula["variables"]]
    starts = initial_points(formula, seed)
    objective = make_one_stage_square(formula)
    x, value = optimize_objective(objective, starts, bounds, maxiter=maxiter)
    # This baseline mirrors the single-stage tolerance behavior criticized in the paper.
    verdict = "sat" if value <= tolerance else "unsat-guess"
    assignment = as_env(formula, x.tolist())
    return {
        "id": formula["id"],
        "verdict": verdict,
        "assignment": assignment,
        "validated_model": bool(verdict == "sat" and formula_holds(formula, assignment)),
        "smooth_objective": float(value),
        "s2_objective": float(s2_objective(formula, x.tolist())),
        "runtime_s": time.perf_counter() - started,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", default=str(WORKSPACE / "data" / "benchmark_formulas.json"))
    parser.add_argument("--output", default=str(WORKSPACE / "outputs" / "baseline_predictions.jsonl"))
    parser.add_argument("--seed", type=int, default=11)
    parser.add_argument("--maxiter", type=int, default=300)
    parser.add_argument("--tolerance", type=float, default=1e-24)
    args = parser.parse_args()
    rows = [solve_formula(f, args.seed + i, args.maxiter, args.tolerance) for i, f in enumerate(load_suite(args.suite))]
    write_jsonl(args.output, rows)


if __name__ == "__main__":
    main()
