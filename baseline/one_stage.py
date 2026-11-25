"""One-stage optimisation baselines (standard library only).

``--mode tolerance`` (Grater-style): minimise the squared-residual objective
    sum_clauses prod_lits dist_sq(lit) with multi-start Nelder-Mead and report
    SAT as soon as the objective drops below a fixed tolerance.  This is the
    tolerance-based acceptance the paper criticises: it can report spurious
    models near zero and in rounding gaps.

``--mode ulp`` (XSat-style): minimise the squared-ULP objective
    sum_clauses prod_lits ulp(lit)^2 directly from random starts (no staged
    smooth search, no projection, no lattice refinement) and report SAT only
    for an exactly validated model.

Both use deterministic evaluation budgets comparable to the reference solver.
"""
from __future__ import annotations

import argparse
import math
import random
import sys
from pathlib import Path
from typing import Callable

WORKSPACE = Path(__file__).resolve().parents[1]
if str(WORKSPACE) not in sys.path:
    sys.path.insert(0, str(WORKSPACE))

from data.fpformula import (  # noqa: E402
    F32, F64, check_model, compile_formula, from_ordinal, load_formula, ordinal, round32, write_result,
)

BIG = 1e300


def nelder_mead(f: Callable[[list[float]], float], x0: list[float], steps: list[float], maxfev: int) -> tuple[list[float], float]:
    n = len(x0)
    if n == 0:
        return list(x0), f(x0)
    rho, chi = 1.0, (1.0 + 2.0 / n if n > 1 else 2.0)
    psi, sigma = ((0.75 - 1.0 / (2 * n), 1.0 - 1.0 / n) if n > 1 else (0.5, 0.5))
    pts = [list(x0)] + [[x0[k] + (steps[i] if (k == i) else 0.0) for k in range(n)] for i in range(n)]
    vals = [f(p) for p in pts]
    fev = n + 1
    while fev < maxfev:
        order = sorted(range(n + 1), key=vals.__getitem__)
        pts = [pts[i] for i in order]
        vals = [vals[i] for i in order]
        if vals[0] == 0.0 or (vals[-1] == vals[0] and pts[-1] == pts[0]):
            break
        cen = [sum(p[k] for p in pts[:-1]) / n for k in range(n)]
        w = pts[-1]
        xr = [cen[k] + rho * (cen[k] - w[k]) for k in range(n)]
        fr = f(xr)
        fev += 1
        if fr < vals[0]:
            xe = [cen[k] + chi * (xr[k] - cen[k]) for k in range(n)]
            fe = f(xe)
            fev += 1
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
        else:
            if fr < vals[-1]:
                xc = [cen[k] + psi * (xr[k] - cen[k]) for k in range(n)]
                fc = f(xc)
                ok = fc <= fr
            else:
                xc = [cen[k] - psi * (cen[k] - w[k]) for k in range(n)]
                fc = f(xc)
                ok = fc < vals[-1]
            fev += 1
            if ok:
                pts[-1], vals[-1] = xc, fc
            else:
                for j in range(1, n + 1):
                    pts[j] = [pts[0][k] + sigma * (pts[j][k] - pts[0][k]) for k in range(n)]
                    vals[j] = f(pts[j])
                    fev += 1
    i = min(range(n + 1), key=vals.__getitem__)
    return pts[i], vals[i]


def sq(lv: float, op: str, rv: float) -> float:
    if not (math.isfinite(lv) and math.isfinite(rv)):
        return BIG
    if op == "==":
        d = lv - rv
    elif op == "<=":
        d = max(0.0, lv - rv)
    elif op == ">=":
        d = max(0.0, rv - lv)
    elif op == "<":
        d = max(0.0, lv - rv) if lv < rv else (lv - rv)
    else:
        d = max(0.0, rv - lv) if lv > rv else (rv - lv)
    return min(BIG, d * d)


def ulp(lv: float, op: str, rv: float, sort: str) -> float:
    if not (math.isfinite(lv) and math.isfinite(rv)):
        return 2.0 ** 62
    holds = {"==": lv == rv, "<=": lv <= rv, ">=": lv >= rv, "<": lv < rv, ">": lv > rv}[op]
    if holds:
        return 0.0
    return float(abs(ordinal(lv, sort) - ordinal(rv, sort)) + (1 if op in ("<", ">") else 0))


def solve(formula: dict, mode: str, seed: int, starts: int, fev_base: int, fev_per_dim: int,
          fev_cap: int, tolerance: float) -> tuple[str, dict | None]:
    names, sorts, lo, hi, clauses = compile_formula(formula)
    d = len(names)
    width = [h - l for l, h in zip(lo, hi)]
    rng = random.Random(seed)
    fev = min(fev_cap, fev_base + fev_per_dim * d)

    def clamp(x: list[float]) -> list[float]:
        out = []
        for v, l, h, s in zip(x, lo, hi, sorts):
            v = 0.0 if v != v else min(max(v, l), h)
            if s == F32:
                v = round32(v)
                if v < l or v > h:
                    v = from_ordinal(ordinal(v, F32) + (1 if v < l else -1), F32)
            out.append(v)
        return out

    def objective(x: list[float]) -> float:
        y = clamp(x)
        pen = sum((a - b) * (a - b) for a, b in zip(x, y) if a == a)
        total = 0.0
        for clause in clauses:
            p = 1.0
            for lf, op, rf, s in clause:
                t = sq(lf(y), op, rf(y)) if mode == "tolerance" else ulp(lf(y), op, rf(y), s) ** 2
                p *= t
                if p == 0.0:
                    break
            total += p
        if mode != "tolerance" and pen:
            pen = 1.0 + pen
        return min(BIG, total + pen)

    for _ in range(starts):
        x0 = [rng.uniform(l, h) for l, h in zip(lo, hi)]
        steps = [0.05 * abs(v) if v else 0.01 * w for v, w in zip(x0, width)]
        x, v = nelder_mead(objective, x0, steps, fev)
        y = clamp(x)
        assignment = dict(zip(names, y))
        if mode == "tolerance":
            if v <= tolerance:
                return "sat", assignment
        elif v == 0.0 and check_model(formula, assignment)[0]:
            return "sat", assignment
    return "unsat-guess", None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--formula", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--mode", choices=["tolerance", "ulp"], required=True)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--starts", type=int, default=30)
    ap.add_argument("--fev-base", type=int, default=300)
    ap.add_argument("--fev-per-dim", type=int, default=100)
    ap.add_argument("--fev-cap", type=int, default=4000)
    ap.add_argument("--tolerance", type=float, default=1e-24)
    args = ap.parse_args()
    verdict, assignment = solve(load_formula(args.formula), args.mode, args.seed, args.starts,
                                args.fev_base, args.fev_per_dim, args.fev_cap, args.tolerance)
    write_result(args.output, verdict, assignment)


if __name__ == "__main__":
    main()
