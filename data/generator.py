"""Random QF_FP-style formula generator (standard library only).

Families are modelled on the structure of the paper's benchmark suites:

* ``poly``    random CNF over polynomial (in)equalities on 3-16 variables,
              like the randomly generated ``test_v*`` formulas;
* ``chain``   anchored affine equality chains, the paper's motivating
              "20-variable chain anchored at a tiny constant", at tiny,
              subnormal, normal and large magnitudes;
* ``window``  narrow, tiny and subnormal feasible windows, products that
              underflow, and catastrophic cancellation (XSat/Grater
              failure modes);
* ``program`` unrolled numeric programs in SSA form (Newton square root,
              Taylor sine, Horner evaluation, plane rotations), like the
              bounded-model-checking ``sqrt.c``/``sin.c``/``gaussian.c``
              formulas, some steps in float32;
* ``unsat``   formulas that are unsatisfiable under IEEE-754 semantics but
              have tiny or zero real-valued residuals (no float square root,
              a window below the smallest subnormal, a gap between adjacent
              float32 values, ...), each certified by an exact lattice
              argument, padded with satisfiable distractor clauses.

Satisfiable formulas are built around a secret random assignment that is
verified to be a model and then discarded: it is never written out.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path
from typing import Any

WORKSPACE = Path(__file__).resolve().parents[1]
if str(WORKSPACE) not in sys.path:
    sys.path.insert(0, str(WORKSPACE))

from data.fpformula import (  # noqa: E402
    F32, F64, MIN_SUB32, MIN_SUB64, check_model, eval_expr, from_ordinal, literal_holds,
    nulp, ordinal, round32, to_sort,
)


# ---------------------------------------------------------------- builders --

def add(*a: Any) -> dict:
    return {"op": "add", "args": list(a)}


def sub(a: Any, b: Any) -> dict:
    return {"op": "sub", "args": [a, b]}


def mul(*a: Any) -> dict:
    return {"op": "mul", "args": list(a)}


def div(a: Any, b: Any) -> dict:
    return {"op": "div", "args": [a, b]}


def lit(left: Any, op: str, right: Any, sort: str = F64) -> dict:
    d = {"left": left, "op": op, "right": right}
    if sort != F64:
        d["sort"] = sort
    return d


class Builder:
    def __init__(self, rng: random.Random, prefix: str = "x") -> None:
        self.rng = rng
        self.vars: list[dict] = []
        self.env: dict[str, float] = {}
        self.clauses: list[list[dict]] = []
        self.prefix = prefix

    def var(self, value: float, lo: float, hi: float, sort: str = F64, name: str | None = None) -> str:
        name = name or f"{self.prefix}{len(self.vars)}"
        value = to_sort(value, sort)
        lo, hi = to_sort(lo, sort), to_sort(hi, sort)
        assert lo <= value <= hi, (name, lo, value, hi)
        self.vars.append({"name": name, "sort": sort, "bounds": [lo, hi]})
        self.env[name] = value
        return name

    def val(self, expr: Any, sort: str = F64) -> float:
        return eval_expr(expr, self.env, sort)

    def add_clause(self, lits: list[dict], check: bool = True) -> None:
        if check:
            assert any(literal_holds(l, self.env) for l in lits), lits
        self.clauses.append(lits)

    def formula(self, fid: str) -> dict:
        return {"id": fid, "variables": self.vars, "clauses": self.clauses}


def rmag(rng: random.Random, e_lo: float, e_hi: float) -> float:
    return 2.0 ** rng.uniform(e_lo, e_hi)


def rsigned(rng: random.Random, e_lo: float, e_hi: float, p_neg: float = 0.5) -> float:
    v = rmag(rng, e_lo, e_hi)
    return -v if rng.random() < p_neg else v


def pow2_above(v: float, extra: int = 2) -> float:
    v = abs(v)
    if v == 0.0:
        return 1.0
    return 2.0 ** min(1023, math.frexp(v)[1] + extra)


# ------------------------------------------------------- shared literals ----

def true_relation(b: Builder, expr: Any, sort: str, p_eq: float, p_tight: float) -> dict:
    """A literal ``expr op c`` that holds at the planted point."""
    rng = b.rng
    p = b.val(expr, sort)
    if rng.random() < p_eq:
        return lit(expr, "==", p, sort)
    op = rng.choice(["<=", "<", ">=", ">"])
    up = op in ("<=", "<")
    if rng.random() < p_tight:
        steps = 0 if op in ("<=", ">=") else rng.randint(1, 3)
        c = nulp(p, steps if up else -steps, sort)
    else:
        slack = abs(p) * 2.0 ** -rng.uniform(2, 30) if p != 0.0 else rmag(rng, -40, -10)
        c = to_sort(p + slack if up else p - slack, sort)
    out = lit(expr, op, c, sort)
    k = 0
    while not literal_holds(out, b.env):
        k += 1
        c = nulp(c, k if up else -k, sort)
        out = lit(expr, op, c, sort)
    return out


def random_relation(b: Builder, expr: Any, sort: str, ref_env: dict[str, float]) -> dict:
    p = eval_expr(expr, ref_env, sort)
    if not math.isfinite(p):
        p = 0.0
    return lit(expr, b.rng.choice(["<=", "<", ">=", ">", "=="]), p, sort)


def rand_poly(b: Builder, names: list[str], n_terms: int, sort: str, p_quad: float) -> Any:
    rng = b.rng
    terms = []
    for _ in range(n_terms):
        coef = to_sort(rsigned(rng, -3, 3), sort)
        i = rng.choice(names)
        if rng.random() < p_quad:
            j = rng.choice(names)
            terms.append(mul(coef, i, j))
        else:
            terms.append(mul(coef, i))
    if rng.random() < 0.3:
        terms.append(to_sort(rsigned(rng, -2, 4), sort))
    return terms[0] if len(terms) == 1 else add(*terms)


# ---------------------------------------------------------------- families --

def fam_poly(rng: random.Random, fid: str, d: int, m: int, eq_frac: float, sort: str,
             r_exp: int, max_terms: int, p_quad: float) -> dict:
    while True:
        b = Builder(rng)
        r = 2.0 ** r_exp
        names = [b.var(rsigned(rng, r_exp - 12, r_exp), -r, r, sort) for _ in range(d)]
        other = {n: to_sort(rng.uniform(-r, r), sort) for n in names}
        n_eq = min(d - 1, max(0, round(eq_frac * m)))
        ok = True
        for c in range(m):
            k = rng.choices([1, 2, 3], [0.6, 0.3, 0.1])[0] if c >= n_eq else 1
            t = rng.randrange(k)
            lits = []
            for j in range(k):
                for _ in range(20):
                    poly = rand_poly(b, names, rng.randint(1, max_terms), sort, p_quad)
                    p = b.val(poly, sort)
                    if math.isfinite(p) and p != 0.0:
                        break
                else:
                    ok = False
                    break
                if j == t:
                    lits.append(true_relation(b, poly, sort, 1.0 if c < n_eq else 0.0, 0.4))
                else:
                    lits.append(random_relation(b, poly, sort, other))
            if not ok:
                break
            b.add_clause(lits)
        if ok:
            rng.shuffle(b.clauses)
            return b


def fam_chain(rng: random.Random, fid: str, n: int, scale_exp: float, sort: str, n_guards: int,
              weights: tuple[float, float, float] = (0.15, 0.3, 0.55), p_pow2: float = 0.0) -> dict:
    while True:
        b = Builder(rng)
        xs = [rsigned(rng, scale_exp - 2, scale_exp, 0.2)]
        exprs: list[Any] = []
        for i in range(n - 1):
            prev = xs[-1]
            for _ in range(50):
                kind = rng.choices(["copy", "scale", "affine"], list(weights))[0]
                a = to_sort(rsigned(rng, -1, 1, 0.25), sort)
                if p_pow2 and rng.random() < p_pow2:
                    a = math.copysign(2.0 ** rng.choice([-1, 1]), a)  # exact scaling step
                bb = to_sort(rsigned(rng, math.frexp(prev)[1] - 6, math.frexp(prev)[1], 0.5), sort) if prev != 0 else 0.0
                name = f"x{i}"
                if kind == "copy":
                    e: Any = name
                elif kind == "scale":
                    e = mul(a, name)
                else:
                    e = add(mul(a, name), bb)
                env = {name: to_sort(prev, sort)}
                nxt = eval_expr(e, env, sort)
                if math.isfinite(nxt) and nxt != 0.0 and abs(nxt) < 2.0 ** (scale_exp + 12) and abs(nxt) > 2.0 ** (scale_exp - 14) and abs(nxt) >= 2.0 ** -1060:
                    break
            else:
                break
            xs.append(nxt)
            exprs.append(e)
        if len(xs) < n:
            continue
        bound = pow2_above(max(abs(v) for v in xs), 3)
        names = [b.var(v, -bound, bound, sort, name=f"x{i}") for i, v in enumerate(xs)]
        for i, e in enumerate(exprs):
            b.add_clause([lit(names[i + 1], "==", e, sort)])
        anchor = rng.choice(["end", "end", "mid"])
        k = n - 1 if anchor == "end" else rng.randrange(n // 2, n)
        b.add_clause([lit(names[k], "==", xs[k], sort)])
        for _ in range(n_guards):
            j = rng.randrange(n)
            b.add_clause([true_relation(b, names[j], sort, 0.0, 0.5)])
        rng.shuffle(b.clauses)
        return b


def fam_window(rng: random.Random, fid: str, variant: str) -> dict:
    b = Builder(rng)
    if variant == "subnormal_window":
        # x lies in a window of a few subnormal steps; y = x * k is checked exactly.
        lo_k = rng.randint(1, 2 ** 20)
        width = rng.randint(1, 4)
        xv = from_ordinal(lo_k + rng.randint(1, width), F64)
        x = b.var(xv, -1e-300, 1e-300)
        b.add_clause([lit(x, ">", from_ordinal(lo_k, F64))])
        b.add_clause([lit(x, "<=", from_ordinal(lo_k + width, F64))])
        k = to_sort(rmag(rng, 40, 60), F64)
        y = b.var(b.val(mul(k, x)), -1.0, 1.0)
        b.add_clause([lit(y, "==", mul(k, x))])
        z = b.var(rsigned(rng, -8, 8), -512.0, 512.0)
        b.add_clause([true_relation(b, add(mul(to_sort(rsigned(rng, -2, 2), F64), z), y), F64, 0.0, 0.5)])
    elif variant == "underflow_product":
        e = rng.uniform(-535, -520)
        xv, yv = rmag(rng, e - 2, e), rmag(rng, e - 2, e)
        lim = 2.0 ** (e + 4)
        x = b.var(xv, 0.0, lim)
        y = b.var(yv, 0.0, lim)
        b.add_clause([lit(mul(x, y), "==", b.val(mul(x, y)))])
        b.add_clause([true_relation(b, sub(x, y), F64, 0.0, 0.3)])
        b.add_clause([lit(x, ">", 0.0)])
    elif variant == "cancellation":
        e = rng.uniform(45, 52)
        xv = rmag(rng, e - 1, e)
        yv = -(xv - rmag(rng, -6, 6))
        lim = 2.0 ** (e + 2)
        x = b.var(xv, -lim, lim)
        y = b.var(yv, -lim, lim)
        z = b.var(rsigned(rng, -4, 4), -64.0, 64.0)
        b.add_clause([lit(add(x, y), "==", b.val(add(x, y)))])
        b.add_clause([true_relation(b, mul(add(x, y), z), F64, 0.5, 0.5)])
        b.add_clause([true_relation(b, x, F64, 0.0, 0.2)])
    elif variant == "tiny_strict":
        # x > 0 and x <= c with c far below the scale of every other constant.
        c_exp = rng.uniform(-1070, -900)
        cval = rmag(rng, c_exp - 1, c_exp)
        xv = from_ordinal(rng.randint(1, max(1, ordinal(cval, F64))), F64)
        x = b.var(xv, -1e-150, 1e-150)
        b.add_clause([lit(x, ">", 0.0)])
        b.add_clause([lit(x, "<=", cval)])
        w = b.var(rsigned(rng, -3, 3), -16.0, 16.0)
        b.add_clause([true_relation(b, add(mul(w, w), x), F64, 0.0, 0.3)])
    elif variant == "f32_window":
        # float32 variable inside a window holding one or two float32 values.
        base = round32(rsigned(rng, -20, 20))
        k = ordinal(base, F32)
        width = rng.randint(1, 2)
        xv = from_ordinal(k + rng.randint(1, width), F32)
        lim = pow2_above(base, 2)
        x = b.var(xv, -lim, lim, F32)
        lo = from_ordinal(k, F32)
        hi = from_ordinal(k + width, F32)
        b.add_clause([lit(x, ">", lo)])
        b.add_clause([lit(x, "<=", hi)])
        y = b.var(b.val(mul(x, x), F32), 0.0, lim * lim * 4, F32)
        b.add_clause([lit(y, "==", mul(x, x), F32)])
        b.add_clause([true_relation(b, sub(y, x), F32, 0.0, 0.5)])
    else:
        raise ValueError(variant)
    rng.shuffle(b.clauses)
    return b


def fam_program(rng: random.Random, fid: str, kind: str, steps: int, p_f32: float) -> dict:
    while True:
        b = Builder(rng, prefix="v")
        try:
            out = _program_body(b, kind, steps, p_f32)
        except _Retry:
            continue
        if out is not None:
            rng.shuffle(b.clauses)
            return b


class _Retry(Exception):
    pass


def _define(b: Builder, expr: Any, sort: str, lim: float) -> str:
    v = b.val(expr, sort)
    if not math.isfinite(v) or abs(v) > lim / 4:
        raise _Retry
    name = b.var(v, -lim, lim, sort)
    b.add_clause([lit(name, "==", expr, sort)])
    return name


def _program_body(b: Builder, kind: str, steps: int, p_f32: float) -> bool:
    rng = b.rng

    def srt() -> str:
        return F32 if rng.random() < p_f32 else F64

    if kind == "newton_sqrt":
        a = b.var(rmag(rng, 0, 20), 1.0, 2.0 ** 21)
        lim = 2.0 ** 24
        y = _define(b, mul(0.5, add(a, 1.0)), F64, lim)
        for _ in range(steps):
            s = srt()
            y = _define(b, mul(0.5, add(y, div(a, y))), s, lim)
        out = mul(y, y)
        b.add_clause([true_relation(b, sub(out, a), F64, 0.5, 0.6)])
    elif kind == "taylor_sin":
        x = b.var(rsigned(rng, -4, 2), -4.0, 4.0)
        lim = 64.0
        x2 = _define(b, mul(x, x), F64, lim)
        t = x
        s = x
        for k in range(steps):
            c = to_sort(-1.0 / ((2 * k + 2) * (2 * k + 3)), F64)
            srt_k = srt()
            t = _define(b, mul(t, x2, c), srt_k, lim)
            s = _define(b, add(s, t), srt_k, lim)
        b.add_clause([true_relation(b, s, F64, 0.5, 0.6)])
    elif kind == "horner":
        x = b.var(rsigned(rng, -3, 3), -8.0, 8.0)
        lim = 2.0 ** 40
        h_expr: Any = to_sort(rsigned(rng, -2, 2), F64)
        h = _define(b, add(mul(h_expr, x), to_sort(rsigned(rng, -2, 2), F64)), F64, lim)
        for _ in range(steps):
            h = _define(b, add(mul(h, x), to_sort(rsigned(rng, -2, 2), F64)), srt(), lim)
        b.add_clause([true_relation(b, h, F64, 0.5, 0.6)])
        b.add_clause([true_relation(b, x, F64, 0.0, 0.0)])
    elif kind == "rotation":
        u = b.var(rsigned(rng, -2, 0), -1.0, 1.0)
        w = b.var(rsigned(rng, -2, 0), -1.0, 1.0)
        lim = 2.0 ** 20
        p = _define(b, to_sort(rsigned(rng, -1, 1), F64), F64, lim)
        q = _define(b, to_sort(rsigned(rng, -1, 1), F64), F64, lim)
        for _ in range(steps):
            s = srt()
            p2 = _define(b, sub(mul(p, u), mul(q, w)), s, lim)
            q = _define(b, add(mul(p, w), mul(q, u)), s, lim)
            p = p2
        b.add_clause([true_relation(b, p, F64, 0.5, 0.6)])
        b.add_clause([true_relation(b, q, F64, 0.0, 0.6)])
    else:
        raise ValueError(kind)
    return True


# ------------------------------------------------------- certified UNSAT ----

def _monotone_has_solution(g, lo: float, hi: float, c: float, sort: str) -> bool:
    """g nondecreasing on the ``sort`` lattice over [lo, hi]: does g(x) == c?"""
    a, z = ordinal(lo, sort), ordinal(hi, sort)
    if g(from_ordinal(z, sort)) < c:
        return False
    while a < z:
        mid = (a + z) // 2
        if g(from_ordinal(mid, sort)) >= c:
            z = mid
        else:
            a = mid + 1
    return g(from_ordinal(a, sort)) == c


def _copy_chain(b: Builder, src: str, n: int, sort: str, lo: float, hi: float) -> str:
    cur = src
    for _ in range(n):
        nxt = b.var(b.env[cur], lo, hi, sort) if lo <= b.env[cur] <= hi else None
        if nxt is None:
            raise _Retry
        b.add_clause([lit(nxt, "==", cur, sort)])
        cur = nxt
    return cur


def _distractors(b: Builder, d: int, m: int) -> None:
    rng = b.rng
    names = [b.var(rsigned(rng, -6, 4), -16.0, 16.0) for _ in range(d)]
    for _ in range(m):
        poly = rand_poly(b, names, rng.randint(1, 3), F64, 0.4)
        b.add_clause([true_relation(b, poly, F64, 0.3, 0.4)])


def fam_unsat(rng: random.Random, fid: str, variant: str, pad: int) -> dict:
    """Unsatisfiable formulas; the core is certified, the padding is satisfiable."""
    while True:
        b = Builder(rng)
        try:
            _unsat_core(b, variant)
            if pad:
                _distractors(b, rng.randint(2, 2 + pad), rng.randint(2, 2 + 2 * pad))
        except _Retry:
            continue
        rng.shuffle(b.clauses)
        return b


def _unsat_core(b: Builder, variant: str) -> None:
    rng = b.rng
    if variant in ("no_square_root", "no_square_root_f32"):
        sort = F32 if variant.endswith("f32") else F64
        r = 2.0 ** rng.randint(4, 30)
        for _ in range(200):
            c = to_sort(rmag(rng, 1, 2 * math.log2(r) - 2), sort)
            if not _monotone_has_solution(lambda x: eval_expr(mul("x", "x"), {"x": x}, sort), 0.0, to_sort(r, sort), c, sort):
                break
        else:
            raise _Retry
        x = b.var(to_sort(rng.uniform(-r, r), sort), -r, r, F64 if sort == F64 else F32)
        x2 = _copy_chain(b, x, rng.randint(0, 3), b.vars[-1]["sort"], -r, r)
        b.add_clause([lit(mul(x2, x2), "==", c, sort)], check=False)
    elif variant == "below_min_subnormal":
        x = b.var(rmag(rng, -1074, -1000), -1e-300, 1e-300)
        b.add_clause([lit(x, ">", 0.0)])
        x2 = _copy_chain(b, x, rng.randint(1, 4), F64, -1e-300, 1e-300)
        b.add_clause([lit(x2, "<", MIN_SUB64)], check=False)
    elif variant == "below_min_subnormal_f32":
        x = b.var(rmag(rng, -149, -120), -1e-30, 1e-30)
        b.add_clause([lit(x, ">", 0.0, F32)], check=False)
        b.add_clause([lit(x, "<", MIN_SUB32, F32)], check=False)
        b.add_clause([lit(x, ">", 0.0)])
    elif variant == "f32_gap":
        base = round32(rsigned(rng, -10, 20))
        nxt = nulp(base, 1, F32)
        lo_v, hi_v = min(base, nxt), max(base, nxt)
        gap = hi_v - lo_v
        a = lo_v + gap * rng.uniform(0.05, 0.45)
        c = hi_v - gap * rng.uniform(0.05, 0.45)
        assert lo_v < a < c < hi_v
        lim = pow2_above(base, 2)
        x = b.var(lo_v, -lim, lim, F32)
        b.add_clause([lit(x, ">", a)], check=False)
        b.add_clause([lit(x, "<", c)], check=False)
    elif variant == "affine_no_preimage":
        r = 2.0 ** rng.randint(2, 20)
        a = to_sort(rmag(rng, 1.5, 6), F64)
        off = to_sort(rsigned(rng, -2, math.log2(r)), F64)
        g = lambda v: eval_expr(add(mul(a, "x"), off), {"x": v}, F64)  # noqa: E731
        for _ in range(200):
            c = g(rng.uniform(-r, r))
            c = nulp(c, rng.choice([-1, 1]), F64)
            if not _monotone_has_solution(g, -r, r, c, F64):
                break
        else:
            raise _Retry
        x = b.var(rng.uniform(-r, r), -r, r)
        x2 = _copy_chain(b, x, rng.randint(0, 3), F64, -r, r)
        b.add_clause([lit(add(mul(a, x2), off), "==", c)], check=False)
    elif variant == "tiny_contradiction":
        c = rmag(rng, -900, -600)
        x = b.var(c * 2, -1e-150, 1e-150)
        b.add_clause([lit(x, ">=", c)])
        x2 = _copy_chain(b, x, rng.randint(2, 6), F64, -1e-150, 1e-150)
        b.add_clause([lit(x2, "<", c)], check=False)
    else:
        raise ValueError(variant)


# -------------------------------------------------------------- the suite --

CORE_PLAN = (
    [("poly", dict(d=d, m=m, eq_frac=eq, sort=s, r_exp=r, max_terms=3, p_quad=q))
     for d, m, eq, s, r, q in [
         (3, 4, 0.25, F64, 4, 0.3), (3, 5, 0.4, F64, 10, 0.5), (4, 6, 0.3, F64, 7, 0.4),
         (4, 6, 0.5, F32, 6, 0.3), (5, 8, 0.3, F64, 12, 0.5), (5, 8, 0.4, F64, 3, 0.3),
         (6, 10, 0.3, F64, 8, 0.4), (6, 9, 0.3, F32, 5, 0.4)]] * 3
    + [("chain", dict(n=n, scale_exp=e, sort=s, n_guards=g))
       for n, e, s, g in [(6, -430, F64, 1), (10, 0, F64, 1), (12, -1040, F64, 0), (8, 300, F64, 1),
                          (15, -430, F64, 2), (20, -430, F64, 1), (10, 4, F32, 1)]] * 2
    + [("window", dict(variant=v)) for v in
       ["subnormal_window", "underflow_product", "cancellation", "tiny_strict", "f32_window"]] * 2
    + [("program", dict(kind=k, steps=s, p_f32=p)) for k, s, p in
       [("newton_sqrt", 2, 0.0), ("taylor_sin", 2, 0.0), ("horner", 3, 0.3), ("rotation", 2, 0.0),
        ("newton_sqrt", 3, 0.5)]] * 2
    + [("unsat", dict(variant=v, pad=p)) for v, p in
       [("no_square_root", 1), ("no_square_root_f32", 1), ("below_min_subnormal", 1),
        ("below_min_subnormal_f32", 0), ("f32_gap", 1), ("affine_no_preimage", 1),
        ("tiny_contradiction", 1)]] * 2
)

SCALE_PLAN = (
    [("poly", dict(d=d, m=m, eq_frac=eq, sort=s, r_exp=r, max_terms=4, p_quad=q))
     for d, m, eq, s, r, q in [
         (8, 12, 0.0, F64, 8, 0.4), (10, 16, 0.06, F64, 10, 0.4), (12, 18, 0.0, F64, 6, 0.4),
         (12, 18, 0.06, F32, 6, 0.3), (16, 24, 0.04, F64, 9, 0.4), (10, 16, 0.12, F64, 4, 0.3)]] * 3
    + [("chain", dict(n=n, scale_exp=e, sort=s, n_guards=g))
       for n, e, s, g in [(25, -430, F64, 2), (30, 0, F64, 2), (25, -1040, F64, 1), (40, -430, F64, 3),
                          (30, 200, F64, 2), (25, 2, F32, 2), (40, -300, F64, 3)]] * 2
    + [("program", dict(kind=k, steps=s, p_f32=p)) for k, s, p in
       [("newton_sqrt", 5, 0.3), ("taylor_sin", 5, 0.3), ("horner", 8, 0.3), ("rotation", 5, 0.3),
        ("taylor_sin", 8, 0.0)]] * 2
    + [("unsat", dict(variant=v, pad=p)) for v, p in
       [("no_square_root", 6), ("affine_no_preimage", 6), ("tiny_contradiction", 5),
        ("f32_gap", 6), ("below_min_subnormal", 6)]] * 2
)

FAMILIES = {"poly": fam_poly, "chain": fam_chain, "window": fam_window, "program": fam_program, "unsat": fam_unsat}
EXPERIMENTS = {"staged_solver_core": CORE_PLAN, "fp_sat_scale": SCALE_PLAN}


def generate(seed: int | str, opaque_ids: bool = False, reps: int = 1) -> list[dict]:
    rng = random.Random(seed)
    suite = []
    for exp, plan in EXPERIMENTS.items():
        for i, (family, kw) in enumerate(plan * reps):
            fid = f"{exp}-{family}-{i:03d}"
            b = FAMILIES[family](rng, fid, **kw)
            f = b.formula(fid)
            expected = "unsat" if family == "unsat" else "sat"
            if expected == "sat":
                # The builder environment holds the planted model: check it, then drop it.
                ok, why = check_model(f, b.env)
                if not ok:
                    raise AssertionError(f"planted model fails for {fid}: {why}")
            f["expected"] = expected
            f["experiment"] = exp
            f["family"] = family
            suite.append(f)
    if opaque_ids:
        order = list(range(len(suite)))
        rng.shuffle(order)
        for k, idx in enumerate(order):
            suite[idx]["id"] = f"f{k:04d}"
        suite = [suite[i] for i in order]
    return suite


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seed", required=True, help="integer or string seed")
    ap.add_argument("--output", required=True)
    ap.add_argument("--opaque-ids", action="store_true")
    ap.add_argument("--reps", type=int, default=1, help="repeat the family plan this many times")
    args = ap.parse_args()
    seed: int | str = int(args.seed) if args.seed.lstrip("-").isdigit() else args.seed
    suite = generate(seed, args.opaque_ids, args.reps)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps({"formulas": suite}, indent=1) + "\n", encoding="utf-8")
    n_sat = sum(f["expected"] == "sat" for f in suite)
    print(f"wrote {len(suite)} formulas ({n_sat} sat, {len(suite) - n_sat} unsat) to {args.output}")


if __name__ == "__main__":
    main()
