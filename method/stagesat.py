"""StageSAT: staged-optimization floating-point satisfiability (reference).

Follows the paper's Algorithm 1 / Section 3.5:

for each start-over (random starting point in the variable box):
  S1  minimise the projection-aided squared objective
          S1(x) = ||x - P_L(x)||^2 + sum_{clauses in N} prod_{lit} dist_sq(lit)
      where L are the linear equalities (Moore-Penrose projection) and N the
      remaining clauses;                                    (never decides SAT)
  S2  minimise the squared-ULP objective
          S2(x) = sum_clauses prod_{lit} ulp(lit)^2           (0 iff model)
      from the S1 result; validate -> sat;
  S3  minimise S3(n) = S2(nULP(n, x2)) over integer ULP offsets n bounded by
      |n_j| <= N, starting at n = 0; validate -> sat;
otherwise return unsat-guess.

LOCAL_MINIMIZE is basin hopping around a derivative-free local solver
(Nelder-Mead), as in the paper's implementation.  All budgets are counted in
iterations / objective evaluations, never in wall-clock time, so the result is
a deterministic function of the formula and the seed.

Standard library only.  Usage:
    python -m method.stagesat --formula f.json --output out.json [--seed 7]
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

WORKSPACE = Path(__file__).resolve().parents[1]
if str(WORKSPACE) not in sys.path:
    sys.path.insert(0, str(WORKSPACE))

from data.fpformula import (  # noqa: E402
    F32, F64, check_model, compile_formula, from_ordinal, load_formula, ordinal, round32,
    variables, write_result,
)

BIG_ULP = float(2 ** 62)
BIG_SQ = 1e300


# ------------------------------------------------------------- settings ----

@dataclass
class Config:
    seed: int = 7
    n_start_over: int = 6
    s1_hops: int = 2            # basin-hopping iterations around each S1 local solve
    s2_hops: int = 1
    s3_hops: int = 12
    fev_base: int = 300         # Nelder-Mead evaluation budget = base + per_dim * d (capped)
    fev_per_dim: int = 80
    fev_cap: int = 3000
    s3_fev_base: int = 60
    s3_fev_per_dim: int = 12
    s3_fev_cap: int = 600
    s3_bound: int = 64          # |n_j| <= N
    s2_rel_step: float = 1e-6
    s3_local: str = "pattern"   # bounded discrete pattern search ("nm": Nelder-Mead on rounded offsets)
    early_exit: bool = True     # False: spend the whole budget (used only to calibrate CPU budgets)
    use_projection: bool = True
    use_s1: bool = True
    use_s2: bool = True
    use_s3: bool = True
    clause_product: bool = True
    squared_s1: bool = True


# ------------------------------------------------------- affine extraction --

def affine(expr: Any, index: dict[str, int]) -> tuple[dict[int, float], float] | None:
    """Real-arithmetic affine form of an expression, or None if non-linear."""
    if isinstance(expr, (int, float)) and not isinstance(expr, bool):
        return {}, float(expr)
    if isinstance(expr, str):
        return {index[expr]: 1.0}, 0.0
    op = expr["op"]
    args = expr.get("args", [])
    if op == "const":
        return {}, float(expr["value"])
    if op == "var":
        return {index[expr["name"]]: 1.0}, 0.0
    parts = [affine(a, index) for a in args]
    if any(p is None for p in parts):
        return None
    if op == "neg":
        c, k = parts[0]
        return {i: -v for i, v in c.items()}, -k
    if op in ("add", "sub"):
        coef: dict[int, float] = {}
        const = 0.0
        for j, (c, k) in enumerate(parts):
            s = -1.0 if (op == "sub" and j == 1) else 1.0
            for i, v in c.items():
                coef[i] = coef.get(i, 0.0) + s * v
            const += s * k
        return coef, const
    if op == "mul":
        coef, const = {}, 1.0
        linear = None
        scale = 1.0
        for c, k in parts:
            if c:
                if linear is not None:
                    return None
                linear = (c, k)
            else:
                scale *= k
        if linear is None:
            return {}, scale
        c, k = linear
        return {i: v * scale for i, v in c.items()}, k * scale
    if op == "div":
        (c, k), (c2, k2) = parts
        if c2 or k2 == 0.0:
            return None
        return {i: v / k2 for i, v in c.items()}, k / k2
    return None


@dataclass
class Projection:
    """Squared distance to / projection onto {x : A x = b} via (A A^T)^+."""
    rows: list[list[tuple[int, float]]]
    rhs: list[float]
    chol: list[list[tuple[int, float]]] = field(default_factory=list)  # strict lower part, sparse
    diag: list[float] = field(default_factory=list)                    # 0.0 marks a dependent row

    @classmethod
    def build(cls, rows: list[dict[int, float]], rhs: list[float]) -> "Projection | None":
        m = len(rows)
        if m == 0:
            return None
        srows = [sorted(r.items()) for r in rows]
        gram = [[0.0] * m for _ in range(m)]
        for i in range(m):
            ri = rows[i]
            for j in range(i + 1):
                rj = rows[j]
                small, big = (ri, rj) if len(ri) <= len(rj) else (rj, ri)
                s = sum(v * big.get(k, 0.0) for k, v in small.items())
                gram[i][j] = gram[j][i] = s
        low = [[0.0] * m for _ in range(m)]
        diag = [0.0] * m
        for i in range(m):
            s = gram[i][i] - sum(low[i][k] * low[i][k] for k in range(i) if diag[k] > 0.0)
            if s <= 1e-12 * max(gram[i][i], 1e-300):
                diag[i] = 0.0
                continue
            diag[i] = math.sqrt(s)
            for j in range(i + 1, m):
                t = gram[j][i] - sum(low[j][k] * low[i][k] for k in range(i) if diag[k] > 0.0)
                low[j][i] = t / diag[i]
        chol = [[(k, low[i][k]) for k in range(i) if diag[k] > 0.0 and low[i][k] != 0.0] for i in range(m)]
        return cls(srows, list(rhs), chol, diag)

    def _z(self, x: list[float]) -> list[float]:
        z = [0.0] * len(self.rows)
        for i, row in enumerate(self.rows):
            if self.diag[i] == 0.0:
                continue
            r = -self.rhs[i]
            for k, v in row:
                r += v * x[k]
            for k, v in self.chol[i]:
                r -= v * z[k]
            z[i] = r / self.diag[i]
        return z

    def dist_sq(self, x: list[float]) -> float:
        return sum(t * t for t in self._z(x))

    def project(self, x: list[float]) -> list[float]:
        z = self._z(x)
        m = len(self.rows)
        w = [0.0] * m
        for i in range(m - 1, -1, -1):
            if self.diag[i] == 0.0:
                continue
            t = z[i]
            for j in range(i + 1, m):
                if self.diag[j] == 0.0:
                    continue
                for k, v in self.chol[j]:
                    if k == i:
                        t -= v * w[j]
                        break
            w[i] = t / self.diag[i]
        out = list(x)
        for i, row in enumerate(self.rows):
            if w[i] != 0.0:
                for k, v in row:
                    out[k] -= v * w[i]
        return out


# ------------------------------------------------------------- objectives --

def _sq_dist(lv: float, op: str, rv: float) -> float:
    if not (math.isfinite(lv) and math.isfinite(rv)):
        return BIG_SQ
    if op == "==":
        d = lv - rv
    elif op == "<=":
        d = lv - rv if lv > rv else 0.0
    elif op == ">=":
        d = rv - lv if lv < rv else 0.0
    elif op == "<":
        d = (lv - rv) + math.ulp(rv) if lv >= rv else 0.0
    else:  # ">"
        d = (rv - lv) + math.ulp(rv) if lv <= rv else 0.0
    v = d * d
    return v if v < BIG_SQ else BIG_SQ


def _abs_dist(lv: float, op: str, rv: float) -> float:
    return math.sqrt(_sq_dist(lv, op, rv))


def _ulp_lit(lv: float, op: str, rv: float, sort: str) -> float:
    if not (math.isfinite(lv) and math.isfinite(rv)):
        return BIG_ULP
    if op == "==":
        if lv == rv:
            return 0.0
    elif op == "<=":
        if lv <= rv:
            return 0.0
    elif op == ">=":
        if lv >= rv:
            return 0.0
    elif op == "<":
        if lv < rv:
            return 0.0
        return float(abs(ordinal(lv, sort) - ordinal(rv, sort)) + 1)
    else:
        if lv > rv:
            return 0.0
        return float(abs(ordinal(lv, sort) - ordinal(rv, sort)) + 1)
    return float(abs(ordinal(lv, sort) - ordinal(rv, sort)))


class Problem:
    def __init__(self, formula: dict[str, Any], cfg: Config) -> None:
        self.formula = formula
        self.cfg = cfg
        self.names, self.sorts, self.lo, self.hi, self.clauses = compile_formula(formula)
        self.d = len(self.names)
        self.width = [h - l for l, h in zip(self.lo, self.hi)]
        index = {n: i for i, n in enumerate(self.names)}
        rows, rhs, linear = [], [], set()
        if cfg.use_projection:
            for ci, clause in enumerate(formula["clauses"]):
                if len(clause) != 1 or clause[0]["op"] != "==":
                    continue
                left = affine(clause[0]["left"], index)
                right = affine(clause[0]["right"], index)
                if left is None or right is None:
                    continue
                coef = dict(left[0])
                for i, v in right[0].items():
                    coef[i] = coef.get(i, 0.0) - v
                coef = {i: v for i, v in coef.items() if v != 0.0}
                if not coef:
                    continue
                rows.append(coef)
                rhs.append(right[1] - left[1])
                linear.add(ci)
        self.projection = Projection.build(rows, rhs)
        self.nonlinear = [c for ci, c in enumerate(self.clauses) if ci not in linear]
        self.evals = 0

    # x -> a point of the search box on each variable's lattice
    def clamp(self, x: list[float]) -> list[float]:
        out = []
        for v, l, h, s in zip(x, self.lo, self.hi, self.sorts):
            if v != v:
                v = 0.0
            v = l if v < l else (h if v > h else v)
            if s == F32:
                v = round32(v)
                if v < l or v > h:
                    v = from_ordinal(ordinal(v, F32) + (1 if v < l else -1), F32)
            out.append(v)
        return out

    def s1(self, x: list[float]) -> float:
        self.evals += 1
        y = self.clamp(x)
        total = sum((a - b) * (a - b) for a, b in zip(x, y) if a == a)
        if self.projection is not None:
            total += self.projection.dist_sq(y)
        dist = _sq_dist if self.cfg.squared_s1 else _abs_dist
        for clause in self.nonlinear:
            if self.cfg.clause_product:
                p = 1.0
                for lf, op, rf, _ in clause:
                    p *= dist(lf(y), op, rf(y))
                    if p == 0.0:
                        break
            else:
                p = sum(dist(lf(y), op, rf(y)) for lf, op, rf, _ in clause) if not self.holds_clause(clause, y) else 0.0
            total += p
        return total if total < BIG_SQ else BIG_SQ

    def holds_clause(self, clause, y: list[float]) -> bool:
        for lf, op, rf, s in clause:
            if _ulp_lit(lf(y), op, rf(y), s) == 0.0:
                return True
        return False

    def s2_point(self, y: list[float]) -> float:
        total = 0.0
        for clause in self.clauses:
            if self.cfg.clause_product:
                p = 1.0
                for lf, op, rf, s in clause:
                    u = _ulp_lit(lf(y), op, rf(y), s)
                    p *= u * u
                    if p == 0.0:
                        break
            else:
                us = [_ulp_lit(lf(y), op, rf(y), s) for lf, op, rf, s in clause]
                p = 0.0 if min(us) == 0.0 else sum(u * u for u in us)
            total += p
        return total

    def s2(self, x: list[float]) -> float:
        self.evals += 1
        y = self.clamp(x)
        pen = 0.0
        for a, b in zip(x, y):
            if a != b:
                pen += 1.0 + abs(ordinal(a, F64) - ordinal(b, F64)) if a == a else BIG_ULP
        return self.s2_point(y) + pen * pen

    def is_model(self, y: list[float]) -> bool:
        return check_model(self.formula, dict(zip(self.names, y)))[0]


# ----------------------------------------------------------- local search --

def nelder_mead(f: Callable[[list[float]], float], x0: list[float], steps: list[float],
                maxfev: int, f0: float | None = None) -> tuple[list[float], float]:
    """Adaptive Nelder-Mead (Gao & Han parameters), derivative-free."""
    n = len(x0)
    if n == 0:
        return list(x0), f(x0) if f0 is None else f0
    rho, chi = 1.0, 1.0 + 2.0 / n if n > 1 else 2.0
    psi, sigma = (0.75 - 1.0 / (2 * n), 1.0 - 1.0 / n) if n > 1 else (0.5, 0.5)
    pts = [list(x0)]
    for i in range(n):
        p = list(x0)
        p[i] = p[i] + (steps[i] if steps[i] != 0.0 else 1e-300)
        pts.append(p)
    vals = [f0 if f0 is not None else f(pts[0])] + [f(p) for p in pts[1:]]
    fev = n + (0 if f0 is not None else 1)
    while fev < maxfev:
        order = sorted(range(n + 1), key=vals.__getitem__)
        pts = [pts[i] for i in order]
        vals = [vals[i] for i in order]
        if vals[0] == 0.0:
            break
        if vals[-1] == vals[0] and all(pts[-1][k] == pts[0][k] for k in range(n)):
            break
        cen = [sum(p[k] for p in pts[:-1]) / n for k in range(n)]
        worst = pts[-1]
        xr = [cen[k] + rho * (cen[k] - worst[k]) for k in range(n)]
        fr = f(xr)
        fev += 1
        if fr < vals[0]:
            xe = [cen[k] + chi * (xr[k] - cen[k]) for k in range(n)]
            fe = f(xe)
            fev += 1
            if fe < fr:
                pts[-1], vals[-1] = xe, fe
            else:
                pts[-1], vals[-1] = xr, fr
        elif fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
        else:
            if fr < vals[-1]:
                xc = [cen[k] + psi * (xr[k] - cen[k]) for k in range(n)]
                fc = f(xc)
                fev += 1
                accept = fc <= fr
            else:
                xc = [cen[k] - psi * (cen[k] - worst[k]) for k in range(n)]
                fc = f(xc)
                fev += 1
                accept = fc < vals[-1]
            if accept:
                pts[-1], vals[-1] = xc, fc
            else:
                best = pts[0]
                for j in range(1, n + 1):
                    pts[j] = [best[k] + sigma * (pts[j][k] - best[k]) for k in range(n)]
                    vals[j] = f(pts[j])
                    fev += 1
    i = min(range(n + 1), key=vals.__getitem__)
    return pts[i], vals[i]


def lattice_pattern_search(f: Callable[[list[float]], float], n0: list[float], bound: int,
                           maxfev: int, f0: float | None = None) -> tuple[list[float], float]:
    """Bounded discrete local search on integer offsets: per coordinate, try
    steps +-1, +-2, +-4, ..., +-bound and keep the first improvement."""
    n = [float(max(-bound, min(bound, int(round(t))))) for t in n0]
    fn = f(n) if f0 is None else f0
    fev = 1
    steps = []
    s = 1
    while s <= bound:
        steps.append(s)
        s *= 2
    improved = True
    while improved and fn > 0.0 and fev < maxfev:
        improved = False
        for j in range(len(n)):
            for step in steps:
                hit = False
                for sign in (1.0, -1.0):
                    t = n[j] + sign * step
                    if t < -bound or t > bound:
                        continue
                    cand = list(n)
                    cand[j] = t
                    fc = f(cand)
                    fev += 1
                    if fc < fn:
                        n, fn, hit, improved = cand, fc, True, True
                        break
                if hit or fev >= maxfev:
                    break
            if fn == 0.0 or fev >= maxfev:
                break
    return n, fn


def basin_hopping(f: Callable[[list[float]], float], x0: list[float], hops: int,
                  local: Callable[[list[float], float | None], tuple[list[float], float]],
                  perturb: Callable[[list[float]], list[float]]) -> tuple[list[float], float]:
    """Monotonic basin hopping: perturb, re-minimise, keep improvements."""
    x, fx = local(x0, None)
    for _ in range(hops):
        if fx == 0.0:
            break
        y, fy = local(perturb(x), None)
        if fy <= fx:
            x, fx = y, fy
    return x, fx


# ------------------------------------------------------------------ solver --

def solve(formula: dict[str, Any], cfg: Config) -> tuple[str, dict[str, float] | None, dict[str, Any]]:
    prob = Problem(formula, cfg)
    rng = random.Random(cfg.seed)
    d = prob.d
    fev = min(cfg.fev_cap, cfg.fev_base + cfg.fev_per_dim * d)
    s3_fev = min(cfg.s3_fev_cap, cfg.s3_fev_base + cfg.s3_fev_per_dim * d)
    stats: dict[str, Any] = {"stage": None}
    best_x: list[float] | None = None
    best_v = math.inf
    found: list[tuple[str, dict[str, float] | None, dict[str, Any]]] = []

    def done(stage: str, y: list[float]) -> bool:
        if not found:
            found.append(("sat", dict(zip(prob.names, y)), {"stage": stage}))
        return cfg.early_exit

    def rel_steps(x: list[float], rel: float, floor_frac: float) -> list[float]:
        return [rel * abs(v) if v != 0.0 else floor_frac * w for v, w in zip(x, prob.width)]

    def perturb_x(x: list[float]) -> list[float]:
        return [v + rng.uniform(-1.0, 1.0) * (0.5 * abs(v) + 0.01 * w) for v, w in zip(x, prob.width)]

    for start in range(cfg.n_start_over):
        x0 = [rng.uniform(l, h) for l, h in zip(prob.lo, prob.hi)]
        # ---- S1: projection-aided squared objective (search only)
        if cfg.use_s1:
            x1, _ = basin_hopping(
                prob.s1, x0, cfg.s1_hops,
                lambda x, f0: nelder_mead(prob.s1, x, rel_steps(x, 0.05, 0.01), fev, f0),
                perturb_x)
        else:
            x1 = x0
        x1 = prob.clamp(x1)
        if prob.is_model(x1) and not cfg.use_s2 and not cfg.use_s3:
            if done("S1-check", x1):
                break
        # ---- S2: squared-ULP representing function
        if cfg.use_s2:
            x2, v2 = basin_hopping(
                prob.s2, x1, cfg.s2_hops,
                lambda x, f0: nelder_mead(prob.s2, x, rel_steps(x, cfg.s2_rel_step, 1e-12), fev, f0),
                perturb_x)
            x2 = prob.clamp(x2)
        else:
            x2 = x1
        v2 = prob.s2_point(x2)
        if v2 == 0.0 and prob.is_model(x2):
            if done("S2", x2):
                break
            continue
        if v2 < best_v:
            best_v, best_x = v2, x2
        # ---- S3: n-ULP refinement on the floating-point lattice
        if cfg.use_s3:
            bound = cfg.s3_bound
            base = list(x2)

            def stepped(nvec: list[float]) -> list[float]:
                out = []
                for v, t, s in zip(base, nvec, prob.sorts):
                    k = int(round(max(-bound, min(bound, t))))
                    out.append(from_ordinal(ordinal(v, s) + k, s) if k else v)
                return out

            def s3(nvec: list[float]) -> float:
                prob.evals += 1
                return prob.s2_point(prob.clamp(stepped(nvec)))

            def perturb_n(nvec: list[float]) -> list[float]:
                return [t + rng.randint(-2, 2) for t in nvec]

            if cfg.s3_local == "pattern":
                local3 = lambda nv, f0: lattice_pattern_search(s3, nv, bound, s3_fev, f0)  # noqa: E731
            else:
                local3 = lambda nv, f0: nelder_mead(s3, nv, [2.0] * d, s3_fev, f0)  # noqa: E731
            n3, v3 = basin_hopping(s3, [0.0] * d, cfg.s3_hops, local3, perturb_n)
            x3 = prob.clamp(stepped(n3))
            if v3 == 0.0 and prob.is_model(x3):
                if done("S3", x3):
                    break
                continue
            if v3 < best_v:
                best_v, best_x = v3, x3
    if found:
        return found[0]
    stats["best_objective"] = best_v
    return "unsat-guess", None, stats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--formula", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--config", default="{}", help="JSON overrides of Config fields")
    args = ap.parse_args()
    cfg = Config(seed=args.seed, **json.loads(args.config))
    formula = load_formula(args.formula)
    verdict, assignment, stats = solve(formula, cfg)
    write_result(args.output, verdict, assignment, stats=stats)


if __name__ == "__main__":
    main()
