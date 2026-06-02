from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np
from scipy.optimize import minimize

WORKSPACE = Path(__file__).resolve().parents[1]
if str(WORKSPACE) not in sys.path:
    sys.path.insert(0, str(WORKSPACE))

from data.formula_io import as_env, eval_expr, formula_holds, load_suite, variables, write_jsonl


_MASK64 = (1 << 64) - 1
_SIGN64 = 1 << 63


def float_to_ordered_int(x: float) -> int:
    arr = np.array([float(x)], dtype=np.float64)
    bits = int(arr.view(np.uint64)[0])
    return (~bits & _MASK64) if (bits & _SIGN64) else (bits | _SIGN64)


def ordered_int_to_float(i: int) -> float:
    bits = (~i & _MASK64) if not (i & _SIGN64) else (i & ~_SIGN64)
    return float(np.array([bits], dtype=np.uint64).view(np.float64)[0])


def finite_nulp(x: float, n: int) -> float:
    if not math.isfinite(x):
        return 0.0
    idx = float_to_ordered_int(x)
    lo = float_to_ordered_int(-np.finfo(np.float64).max)
    hi = float_to_ordered_int(np.finfo(np.float64).max)
    return ordered_int_to_float(max(lo, min(hi, idx + int(n))))


def ulp_distance(a: float, b: float) -> int:
    if not (math.isfinite(a) and math.isfinite(b)):
        return 10**18
    if a == b:
        return 0
    return abs(float_to_ordered_int(float(a)) - float_to_ordered_int(float(b)))


def literal_ulp_distance(lit: dict[str, Any], env: dict[str, float]) -> int:
    left = eval_expr(lit["left"], env)
    right = eval_expr(lit["right"], env)
    if not (math.isfinite(left) and math.isfinite(right)):
        return 10**18
    op = lit["op"]
    if op == "==":
        return ulp_distance(left, right)
    if op == "<=":
        return 0 if left <= right else ulp_distance(left, right)
    if op == "<":
        if left < right:
            return 0
        return ulp_distance(left, right) + 1
    if op == ">=":
        return 0 if left >= right else ulp_distance(left, right)
    if op == ">":
        if left > right:
            return 0
        return ulp_distance(left, right) + 1
    raise ValueError(f"Unsupported op {op}")


def s2_objective(formula: dict[str, Any], x: list[float]) -> float:
    env = as_env(formula, x)
    total = 0.0
    for clause in formula["clauses"]:
        product = 1.0
        for lit in clause:
            d = min(literal_ulp_distance(lit, env), 10**9)
            product *= float(d * d)
        total += product
    return total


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


def affine_coeff(expr: Any, names: list[str]) -> tuple[np.ndarray, float] | None:
    coeff = np.zeros(len(names), dtype=float)
    if isinstance(expr, (int, float)):
        return coeff, float(expr)
    if isinstance(expr, str):
        coeff[names.index(expr)] = 1.0
        return coeff, 0.0
    op = expr.get("op")
    args = expr.get("args", [])
    if op == "const":
        return coeff, float(expr["value"])
    if op == "var":
        coeff[names.index(expr["name"])] = 1.0
        return coeff, 0.0
    if op == "neg":
        got = affine_coeff(args[0], names)
        return None if got is None else (-got[0], -got[1])
    if op in ("add", "sub"):
        acc_c = np.zeros(len(names), dtype=float)
        acc_b = 0.0
        for i, arg in enumerate(args):
            got = affine_coeff(arg, names)
            if got is None:
                return None
            sign = -1.0 if op == "sub" and i == 1 else 1.0
            acc_c += sign * got[0]
            acc_b += sign * got[1]
        return acc_c, acc_b
    if op == "mul":
        left = affine_coeff(args[0], names)
        right = affine_coeff(args[1], names)
        if left is None or right is None:
            return None
        if np.any(left[0]) and np.any(right[0]):
            return None
        if np.any(left[0]):
            return left[0] * right[1], left[1] * right[1]
        return right[0] * left[1], right[1] * left[1]
    return None


@dataclass
class Projection:
    a: np.ndarray
    b: np.ndarray
    projector: np.ndarray

    def distance_sq(self, x: np.ndarray) -> float:
        residual = self.a @ x - self.b
        delta = self.a.T @ self.projector @ residual
        return float(delta @ delta)

    def project(self, x: np.ndarray) -> np.ndarray:
        residual = self.a @ x - self.b
        return x - self.a.T @ self.projector @ residual


def build_projection(formula: dict[str, Any]) -> tuple[Projection | None, set[int]]:
    names = variables(formula)
    rows: list[np.ndarray] = []
    rhs: list[float] = []
    linear_clause_indexes: set[int] = set()
    for idx, clause in enumerate(formula["clauses"]):
        if len(clause) != 1:
            continue
        lit = clause[0]
        if lit["op"] != "==":
            continue
        l = affine_coeff(lit["left"], names)
        r = affine_coeff(lit["right"], names)
        if l is None or r is None:
            continue
        rows.append(l[0] - r[0])
        rhs.append(r[1] - l[1])
        linear_clause_indexes.add(idx)
    if not rows:
        return None, set()
    a = np.vstack(rows)
    b = np.asarray(rhs, dtype=float)
    projector = np.linalg.pinv(a @ a.T)
    return Projection(a=a, b=b, projector=projector), linear_clause_indexes


def make_s1(formula: dict[str, Any]) -> Callable[[np.ndarray], float]:
    projection, linear_clause_indexes = build_projection(formula)

    def objective(x: np.ndarray) -> float:
        env = as_env(formula, x.tolist())
        total = projection.distance_sq(x) if projection is not None else 0.0
        for idx, clause in enumerate(formula["clauses"]):
            if idx in linear_clause_indexes:
                continue
            product = 1.0
            for lit in clause:
                product *= literal_square_distance(lit, env)
            total += product
        return float(total if math.isfinite(total) else 1e300)

    return objective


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
        points.append(np.full(len(lo), finite_nulp(c, 1), dtype=float))
    projection, _ = build_projection(formula)
    if projection is not None:
        points.extend([projection.project(p) for p in list(points)])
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
        x = np.asarray(result.x, dtype=float)
        lo = np.array([b[0] for b in bounds])
        hi = np.array([b[1] for b in bounds])
        x = np.clip(np.nan_to_num(x, nan=0.0, posinf=hi, neginf=lo), lo, hi)
        v = objective(x)
        if v < best_v:
            best_x, best_v = x, v
        if best_v == 0:
            break
    return best_x, float(best_v)


def s3_refine(formula: dict[str, Any], x: np.ndarray, radius: int, beam_width: int = 256) -> tuple[np.ndarray, float]:
    best_x = x.copy()
    best_v = s2_objective(formula, best_x.tolist())
    if (2 * radius + 1) ** len(x) <= beam_width:
        offsets = itertools.product(range(-radius, radius + 1), repeat=len(x))
    else:
        # The paper's S3 is a local minimization over an integer ULP-offset
        # vector.  For dimensions where exhaustive enumeration is not viable,
        # keep the best joint offset vectors after expanding each coordinate.
        beam: list[tuple[tuple[int, ...], float]] = [(tuple([0] * len(x)), best_v)]
        for dim in range(len(x)):
            expanded: list[tuple[tuple[int, ...], float]] = []
            for offsets_so_far, _ in beam:
                for step in range(-radius, radius + 1):
                    off = list(offsets_so_far)
                    off[dim] = step
                    candidate = np.array([finite_nulp(v, n) for v, n in zip(x, off, strict=True)], dtype=float)
                    v = s2_objective(formula, candidate.tolist())
                    expanded.append((tuple(off), v))
                    if v == 0:
                        return candidate, 0.0
            expanded.sort(key=lambda item: item[1])
            beam = expanded[:beam_width]
        offsets = (off for off, _ in beam)
    for off in offsets:
        candidate = np.array([finite_nulp(v, n) for v, n in zip(x, off, strict=True)], dtype=float)
        v = s2_objective(formula, candidate.tolist())
        if v < best_v:
            best_x, best_v = candidate, v
        if best_v == 0:
            break
    return best_x, float(best_v)


def solve_formula(formula: dict[str, Any], seed: int, maxiter: int, s3_radius: int, s3_beam_width: int) -> dict[str, Any]:
    started = time.perf_counter()
    bounds = [(float(v.get("bounds", [-10.0, 10.0])[0]), float(v.get("bounds", [-10.0, 10.0])[1])) for v in formula["variables"]]
    starts = initial_points(formula, seed)

    s1 = make_s1(formula)
    x1, v1 = optimize_objective(s1, starts, bounds, maxiter=maxiter)

    s2 = lambda z: s2_objective(formula, z.tolist())
    s2_starts = [x1] + starts[:6]
    x2, v2 = optimize_objective(s2, s2_starts, bounds, maxiter=maxiter)
    if formula_holds(formula, as_env(formula, x2.tolist())):
        verdict = "sat"
        x_final, v3 = x2, 0.0
    else:
        x3, v3 = s3_refine(formula, x2, s3_radius, beam_width=s3_beam_width)
        if formula_holds(formula, as_env(formula, x3.tolist())):
            verdict = "sat"
            x_final = x3
        else:
            verdict = "unsat-guess"
            x_final = x3
    return {
        "id": formula["id"],
        "verdict": verdict,
        "assignment": as_env(formula, x_final.tolist()),
        "validated_model": bool(verdict == "sat" and formula_holds(formula, as_env(formula, x_final.tolist()))),
        "s1_objective": float(v1),
        "s2_objective": float(v2),
        "s3_objective": float(v3),
        "runtime_s": time.perf_counter() - started,
    }


def run_suite(args: argparse.Namespace) -> None:
    rows = []
    for i, formula in enumerate(load_suite(args.suite)):
        rows.append(
            solve_formula(
                formula,
                seed=args.seed + i,
                maxiter=args.maxiter,
                s3_radius=args.s3_radius,
                s3_beam_width=args.s3_beam_width,
            )
        )
    write_jsonl(args.output, rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", default=str(WORKSPACE / "data" / "benchmark_formulas.json"))
    parser.add_argument("--output", default=str(WORKSPACE / "outputs" / "stagesat_predictions.jsonl"))
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--maxiter", type=int, default=300)
    parser.add_argument("--s3-radius", type=int, default=3)
    parser.add_argument("--s3-beam-width", type=int, default=256)
    run_suite(parser.parse_args())


if __name__ == "__main__":
    main()
