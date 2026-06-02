from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path
from typing import Any, Callable

import numpy as np
from scipy.optimize import minimize

WORKSPACE = Path(__file__).resolve().parents[1]
if str(WORKSPACE) not in sys.path:
    sys.path.insert(0, str(WORKSPACE))

from data.formula_io import as_env, eval_expr, formula_holds, load_suite, write_jsonl


def literal_square_distance(lit: dict[str, Any], env: dict[str, float]) -> float:
    left = eval_expr(lit["left"], env)
    right = eval_expr(lit["right"], env)
    if not (math.isfinite(left) and math.isfinite(right)):
        return 1e300
    op = lit["op"]
    if op == "==":
        return (left - right) ** 2
    if op == "<=":
        return max(0.0, left - right) ** 2
    if op == "<":
        return max(0.0, np.nextafter(left, math.inf) - right) ** 2
    if op == ">=":
        return max(0.0, right - left) ** 2
    if op == ">":
        return max(0.0, np.nextafter(right, math.inf) - left) ** 2
    raise ValueError(f"Unsupported op {op}")


def make_one_stage_square(formula: dict[str, Any]) -> Callable[[np.ndarray], float]:
    def objective(x: np.ndarray) -> float:
        env = as_env(formula, x.tolist())
        total = 0.0
        for clause in formula["clauses"]:
            product = 1.0
            for lit in clause:
                product *= literal_square_distance(lit, env)
            total += product
        return float(total if math.isfinite(total) else 1e300)

    return objective


def initial_points(formula: dict[str, Any], seed: int) -> list[np.ndarray]:
    rng = np.random.default_rng(seed)
    lo = np.array([v.get("bounds", [-10.0, 10.0])[0] for v in formula["variables"]], dtype=float)
    hi = np.array([v.get("bounds", [-10.0, 10.0])[1] for v in formula["variables"]], dtype=float)
    points = [np.zeros(len(lo)), (lo + hi) / 2.0, lo, hi]
    constants: list[float] = []
    for clause in formula["clauses"]:
        for lit in clause:
            for side in ("left", "right"):
                expr = lit[side]
                if isinstance(expr, (int, float)):
                    constants.append(float(expr))
                elif isinstance(expr, dict) and expr.get("op") == "const":
                    constants.append(float(expr["value"]))
    for c in constants:
        points.append(np.full(len(lo), c, dtype=float))
        if math.isfinite(c):
            points.append(np.full(len(lo), np.nextafter(c, math.inf), dtype=float))
    for _ in range(12):
        points.append(rng.uniform(lo, hi))
    return [np.clip(np.nan_to_num(p, nan=0.0), lo, hi) for p in points]


def optimize_objective(
    objective: Callable[[np.ndarray], float],
    starts: list[np.ndarray],
    bounds: list[tuple[float, float]],
    maxiter: int,
) -> tuple[np.ndarray, float]:
    best_x = starts[0].copy()
    best_v = objective(best_x)
    lo = np.array([b[0] for b in bounds])
    hi = np.array([b[1] for b in bounds])
    for start in starts:
        v = objective(start)
        if v < best_v:
            best_x, best_v = start.copy(), v
        result = minimize(
            objective,
            start,
            method="Nelder-Mead",
            options={"maxiter": maxiter, "xatol": 0.0, "fatol": 0.0, "disp": False},
        )
        x = np.clip(np.nan_to_num(np.asarray(result.x, dtype=float), nan=0.0, posinf=hi, neginf=lo), lo, hi)
        v = objective(x)
        if v < best_v:
            best_x, best_v = x, v
    return best_x, float(best_v)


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
