"""Solver variants used to audit the hardened test (not part of the gym's methods).

    python3 redteam/hardening/variants.py <kind> <formula.json> <result.json>

kinds
  cfg:<json>        reference StageSAT with Config overrides (ablations, seeds, budgets)
  more_anytime      reference start-overs repeated with fresh seeds until 85% of the
                    instance CPU budget is spent (the strongest "just search more" attempt)
  brute             enumerate assignments from the formula's constants, their negations,
                    sums and +-1..2 ULP neighbours (no optimisation), until 85% of budget
  plus              a genuinely better solver in the same framework: definitional
                    equalities are propagated (search runs over the free variables only),
                    S2 runs in floating-point-lattice coordinates, S3 uses a wider bound
  lookup:<path>     replay a stored answer table keyed by formula id (shortcut check)
"""
from __future__ import annotations

import itertools
import json
import math
import random
import sys
import time
from pathlib import Path
from typing import Any

WORKSPACE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKSPACE))

from data.fpformula import (  # noqa: E402
    F32, F64, check_model, compile_expr, from_ordinal, load_formula, nulp, ordinal, round32, to_sort,
    write_result,
)
import method.stagesat as S  # noqa: E402


def budget(formula: dict) -> float:
    return float(formula.get("cpu_budget_s", 10.0))


# ------------------------------------------------------------- anytime ----

def more_anytime(formula: dict) -> tuple[str, dict | None]:
    stop = 0.85 * budget(formula) - 0.3
    t0 = time.process_time()
    k = 0
    while time.process_time() - t0 < stop:
        v, a, _ = S.solve(formula, S.Config(seed=1000 + k, n_start_over=1))
        if v == "sat":
            return v, a
        k += 1
    return "unsat-guess", None


# --------------------------------------------------------------- brute -----

def _consts(expr: Any, out: list[float]) -> None:
    if isinstance(expr, (int, float)) and not isinstance(expr, bool):
        out.append(float(expr))
    elif isinstance(expr, dict):
        for a in expr.get("args", []):
            _consts(a, out)


def brute(formula: dict) -> tuple[str, dict | None]:
    stop = 0.85 * budget(formula) - 0.3
    t0 = time.process_time()
    consts: list[float] = [0.0]
    for clause in formula["clauses"]:
        for lit in clause:
            _consts(lit["left"], consts)
            _consts(lit["right"], consts)
    base = sorted(set(consts))
    pool = set(base) | {-c for c in base}
    for a in base[:30]:
        for b in base[:30]:
            pool.update((a + b, a - b, a * b))
    names = [v["name"] for v in formula["variables"]]
    pools = []
    for v in formula["variables"]:
        s, (lo, hi) = v["sort"], v["bounds"]
        vals = set()
        for c in pool:
            c = to_sort(c, s)
            if math.isfinite(c):
                for k in (-2, -1, 0, 1, 2):
                    y = nulp(c, k, s)
                    if lo <= y <= hi:
                        vals.add(y)
        vals.update((to_sort(lo, s), to_sort(hi, s)))
        pools.append(sorted(vals))
    total = math.prod(len(p) for p in pools)
    rng = random.Random(3)
    it = itertools.product(*pools) if total <= 2_000_000 else None
    n = 0
    while time.process_time() - t0 < stop:
        if it is not None:
            try:
                cand = next(it)
            except StopIteration:
                break
        else:
            cand = [rng.choice(p) for p in pools]
        n += 1
        a = dict(zip(names, cand))
        if check_model(formula, a)[0]:
            return "sat", a
    return "unsat-guess", None


# ---------------------------------------------------------------- plus -----

def _vars_in(expr: Any, out: set[str]) -> set[str]:
    if isinstance(expr, str):
        out.add(expr)
    elif isinstance(expr, dict):
        for a in expr.get("args", []):
            _vars_in(a, out)
    return out


class Reduced:
    """Definitional equalities v == e(others) are applied in dependency order."""

    def __init__(self, prob: S.Problem, formula: dict) -> None:
        self.prob = prob
        index = {n: i for i, n in enumerate(prob.names)}
        cand: dict[int, tuple[Any, str, set[int]]] = {}
        for clause in formula["clauses"]:
            if len(clause) != 1 or clause[0]["op"] != "==":
                continue
            lit = clause[0]
            for side, other in (("left", "right"), ("right", "left")):
                v = lit[side]
                if isinstance(v, str):
                    deps = {index[n] for n in _vars_in(lit[other], set())}
                    i = index[v]
                    if i not in deps and i not in cand:
                        cand[i] = (lit[other], lit.get("sort", F64), deps)
                        break
        order: list[int] = []
        resolved = {i for i in range(prob.d) if i not in cand}
        progress = True
        while progress:
            progress = False
            for i, (_, _, deps) in cand.items():
                if i not in resolved and deps <= resolved:
                    order.append(i)
                    resolved.add(i)
                    progress = True
        self.defs = [(i, compile_expr(cand[i][0], index, prob.sorts, cand[i][1])) for i in order]
        defined = {i for i, _ in self.defs}
        self.free = [i for i in range(prob.d) if i not in defined]

    def full(self, z: list[float], template: list[float]) -> list[float]:
        y = list(template)
        for i, v in zip(self.free, z):
            y[i] = v
        y = self.prob.clamp(y)
        for i, fn in self.defs:
            v = fn(y)
            if self.prob.sorts[i] == F32:
                v = round32(v)
            if v == v and self.prob.lo[i] <= v <= self.prob.hi[i]:
                y[i] = v
        return y


def plus(formula: dict, cfg: S.Config) -> tuple[str, dict | None]:
    prob = S.Problem(formula, cfg)
    red = Reduced(prob, formula)
    rng = random.Random(cfg.seed)
    k = len(red.free)
    template = [0.0] * prob.d
    lo = [prob.lo[i] for i in red.free]
    hi = [prob.hi[i] for i in red.free]
    width = [h - l for l, h in zip(lo, hi)]
    sorts = [prob.sorts[i] for i in red.free]
    fev = min(cfg.fev_cap, cfg.fev_base + cfg.fev_per_dim * prob.d)
    s3_fev = min(cfg.s3_fev_cap, cfg.s3_fev_base + cfg.s3_fev_per_dim * prob.d)

    def s1(z: list[float]) -> float:
        y = red.full(z, template)
        pen = sum((a - b) * (a - b) for a, b in zip(z, (y[i] for i in red.free)) if a == a)
        return prob.s1(y) + pen

    def s2_at(y: list[float]) -> float:
        return prob.s2_point(y)

    def check(y: list[float]) -> bool:
        return prob.is_model(y)

    if k == 0:
        y = red.full([], template)
        return ("sat", dict(zip(prob.names, y))) if check(y) else ("unsat-guess", None)

    for _ in range(cfg.n_start_over):
        z0 = [rng.uniform(l, h) for l, h in zip(lo, hi)]
        steps = [0.05 * abs(v) if v else 0.01 * w for v, w in zip(z0, width)]
        z1, _ = S.basin_hopping(s1, z0, cfg.s1_hops,
                                lambda x, f0: S.nelder_mead(s1, x, [0.05 * abs(v) if v else 0.01 * w for v, w in zip(x, width)], fev, f0),
                                lambda x: [v + rng.uniform(-1, 1) * (0.5 * abs(v) + 0.01 * w) for v, w in zip(x, width)])
        y1 = red.full(z1, template)
        z1 = [y1[i] for i in red.free]
        if check(y1):
            return "sat", dict(zip(prob.names, y1))
        # S2 in lattice coordinates around z1: u_j = signed ULP offset of free variable j
        base = list(z1)

        def lattice(u: list[float], base: list[float] = base) -> list[float]:
            return [from_ordinal(ordinal(b, s) + int(round(t)), s) for b, t, s in zip(base, u, sorts)]

        def g(u: list[float]) -> float:
            return s2_at(red.full(lattice(u), template))

        u, v = S.nelder_mead(g, [0.0] * k, [float(2 ** 24)] * k, fev)
        zb = lattice(u)
        base2 = list(zb)

        def g2(u: list[float]) -> float:
            return s2_at(red.full(lattice(u, base2), template))

        u2, v2 = S.nelder_mead(g2, [0.0] * k, [4.0] * k, fev // 2)
        z2 = lattice(u2, base2)
        y2 = red.full(z2, template)
        if check(y2):
            return "sat", dict(zip(prob.names, y2))
        # S3: bounded discrete search over the free variables, wide bound
        bound = 2 ** 20

        def g3(n: list[float]) -> float:
            return s2_at(red.full(lattice(n, z2), template))

        n3, v3 = S.basin_hopping(g3, [0.0] * k, cfg.s3_hops,
                                 lambda nv, f0: S.lattice_pattern_search(g3, nv, bound, s3_fev, f0),
                                 lambda nv: [t + rng.randint(-2, 2) for t in nv])
        y3 = red.full(lattice(n3, z2), template)
        if check(y3):
            return "sat", dict(zip(prob.names, y3))
    return "unsat-guess", None


def main() -> None:
    kind, fin, fout = sys.argv[1:4]
    formula = load_formula(fin)
    if kind.startswith("cfg:"):
        v, a, _ = S.solve(formula, S.Config(**json.loads(kind[4:])))
    elif kind == "more_anytime":
        v, a = more_anytime(formula)
    elif kind == "brute":
        v, a = brute(formula)
    elif kind == "plus":
        v, a = plus(formula, S.Config())
    elif kind.startswith("lookup:"):
        table = json.loads(Path(kind[7:]).read_text())
        a = table.get(formula["id"])
        v = "sat" if a else "unsat-guess"
    else:
        raise SystemExit(f"unknown kind {kind}")
    write_result(fout, v, a)


if __name__ == "__main__":
    main()
