"""Public IEEE-754 semantics for the gym's QF_FP-style formula format.

Standard library only.  This module is the documented meaning of a formula;
solvers may import it (or reimplement it).  The evaluators in ``eval/train``
and ``eval/test`` carry their own private copies of the same semantics, so
editing this file never changes how a submission is scored.

Formula JSON
------------
``{"id": str,
   "variables": [{"name": str, "sort": "float64"|"float32", "bounds": [lo, hi]}],
   "clauses": [[literal, ...], ...]}``

A formula is a CNF: every clause must contain at least one true literal.
A literal is ``{"left": expr, "op": "=="|"<"|"<="|">"|">=", "right": expr,
"sort": "float64"|"float32"}`` (``sort`` defaults to ``float64``).

Expressions are a number (constant), a variable name (string), or
``{"op": name, "args": [expr, ...]}`` with ``name`` in ``neg``, ``abs``,
``sqrt``, ``add`` (n-ary, left fold), ``sub``, ``mul`` (n-ary, left fold),
``div``.  Every operation is evaluated in the literal's sort with IEEE-754
round-to-nearest-even.  Constants are rounded to the literal's sort; a
float64 variable read in a float32 literal is rounded to float32.

A literal holds only if both sides are finite (no NaN, no infinity) and the
comparison holds (``==`` is IEEE equality, so ``-0.0 == 0.0``).

An assignment is a model iff every variable is assigned a finite value that is
exactly representable in the variable's sort and lies inside ``bounds``
(inclusive), and every clause holds.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path
from typing import Any, Callable

F64 = "float64"
F32 = "float32"
SORTS = (F64, F32)
OPS = ("==", "<", "<=", ">", ">=")

F32_MAX = 3.4028234663852886e38
_F32_OVERFLOW = 3.4028235677973366e38  # (2 - 2**-24) * 2**127: rounds to inf
F64_MAX = 1.7976931348623157e308
MIN_SUB64 = 5e-324
MIN_SUB32 = 1.401298464324817e-45

_MASK63 = (1 << 63) - 1
_MASK31 = (1 << 31) - 1
_SIGN64 = 1 << 63
_SIGN32 = 1 << 31
ORD64_MAX = struct.unpack("<q", struct.pack("<d", F64_MAX))[0]
ORD32_MAX = struct.unpack("<i", struct.pack("<f", F32_MAX))[0]


# ---------------------------------------------------------------- rounding --

def round32(v: float) -> float:
    """Round a Python float (binary64) to the nearest binary32 value (RNE)."""
    if v != v:
        return v
    if v >= _F32_OVERFLOW:
        return math.inf
    if v <= -_F32_OVERFLOW:
        return -math.inf
    try:
        return struct.unpack("<f", struct.pack("<f", v))[0]
    except OverflowError:  # pragma: no cover - guarded above
        return math.copysign(math.inf, v)


def to_sort(v: float, sort: str) -> float:
    return round32(v) if sort == F32 else float(v)


def representable(v: float, sort: str) -> bool:
    if not isinstance(v, float) or not math.isfinite(v):
        return False
    return sort == F64 or round32(v) == v


# ------------------------------------------------------- ordered lattice ---

def ord64(x: float) -> int:
    """Monotone integer index of a finite binary64 value (+0 and -0 -> 0)."""
    bits = struct.unpack("<q", struct.pack("<d", x))[0]
    return bits if bits >= 0 else -(bits & _MASK63)


def from_ord64(k: int) -> float:
    if k > ORD64_MAX:
        k = ORD64_MAX
    elif k < -ORD64_MAX:
        k = -ORD64_MAX
    if k >= 0:
        return struct.unpack("<d", struct.pack("<q", k))[0]
    return struct.unpack("<d", struct.pack("<Q", (-k) | _SIGN64))[0]


def ord32(x: float) -> int:
    bits = struct.unpack("<i", struct.pack("<f", x))[0]
    return bits if bits >= 0 else -(bits & _MASK31)


def from_ord32(k: int) -> float:
    if k > ORD32_MAX:
        k = ORD32_MAX
    elif k < -ORD32_MAX:
        k = -ORD32_MAX
    if k >= 0:
        return struct.unpack("<f", struct.pack("<i", k))[0]
    return struct.unpack("<f", struct.pack("<I", (-k) | _SIGN32))[0]


def ordinal(x: float, sort: str) -> int:
    return ord32(x) if sort == F32 else ord64(x)


def from_ordinal(k: int, sort: str) -> float:
    return from_ord32(k) if sort == F32 else from_ord64(k)


def nulp(x: float, n: int, sort: str = F64) -> float:
    """Step a finite value ``n`` positions along its sort's lattice."""
    if n == 0:
        return x
    return from_ordinal(ordinal(x, sort) + n, sort)


def ulp_distance(a: float, b: float, sort: str = F64) -> int:
    """Number of lattice steps between two finite values of ``sort``."""
    if a == b:
        return 0
    return abs(ordinal(a, sort) - ordinal(b, sort))


# ------------------------------------------------------------ evaluation ---

def _f64_div(a: float, b: float) -> float:
    try:
        return a / b
    except ZeroDivisionError:
        if a != a or a == 0.0:
            return math.nan
        neg = (math.copysign(1.0, a) < 0) != (math.copysign(1.0, b) < 0)
        return -math.inf if neg else math.inf


def _f64_sqrt(a: float) -> float:
    if a != a or a < 0.0:
        return math.nan
    if a == math.inf:
        return a
    return math.sqrt(a)


def eval_expr(expr: Any, env: dict[str, float], sort: str = F64) -> float:
    """Evaluate an expression in ``sort`` under IEEE-754 RNE."""
    if isinstance(expr, bool):
        raise ValueError("boolean is not an expression")
    if isinstance(expr, (int, float)):
        return to_sort(float(expr), sort)
    if isinstance(expr, str):
        return to_sort(env[expr], sort)
    op = expr["op"]
    args = expr.get("args", [])
    r = (lambda v: round32(v)) if sort == F32 else (lambda v: v)
    if op == "const":
        return to_sort(float(expr["value"]), sort)
    if op == "var":
        return to_sort(env[expr["name"]], sort)
    vals = [eval_expr(a, env, sort) for a in args]
    if op == "neg":
        return -vals[0]
    if op == "abs":
        return abs(vals[0])
    if op == "sqrt":
        return r(_f64_sqrt(vals[0]))
    if op == "add":
        acc = vals[0]
        for v in vals[1:]:
            acc = r(acc + v)
        return acc
    if op == "sub":
        return r(vals[0] - vals[1])
    if op == "mul":
        acc = vals[0]
        for v in vals[1:]:
            acc = r(acc * v)
        return acc
    if op == "div":
        return r(_f64_div(vals[0], vals[1]))
    raise ValueError(f"unsupported op {op!r}")


def compare(lv: float, op: str, rv: float) -> bool:
    if not (math.isfinite(lv) and math.isfinite(rv)):
        return False
    if op == "==":
        return lv == rv
    if op == "<=":
        return lv <= rv
    if op == "<":
        return lv < rv
    if op == ">=":
        return lv >= rv
    if op == ">":
        return lv > rv
    raise ValueError(f"unsupported comparison {op!r}")


def literal_sides(lit: dict[str, Any], env: dict[str, float]) -> tuple[float, float]:
    sort = lit.get("sort", F64)
    return eval_expr(lit["left"], env, sort), eval_expr(lit["right"], env, sort)


def literal_holds(lit: dict[str, Any], env: dict[str, float]) -> bool:
    lv, rv = literal_sides(lit, env)
    return compare(lv, lit["op"], rv)


def check_model(formula: dict[str, Any], assignment: dict[str, Any]) -> tuple[bool, str]:
    """Return (is_model, reason)."""
    if not isinstance(assignment, dict):
        return False, "assignment is not an object"
    env: dict[str, float] = {}
    for var in formula["variables"]:
        name = var["name"]
        if name not in assignment:
            return False, f"missing variable {name}"
        v = parse_value(assignment[name])
        if v is None:
            return False, f"unparseable value for {name}"
        sort = var.get("sort", F64)
        if not representable(v, sort):
            return False, f"{name} is not a finite {sort} value"
        lo, hi = var["bounds"]
        if not (lo <= v <= hi):
            return False, f"{name} outside bounds"
        env[name] = v
    for i, clause in enumerate(formula["clauses"]):
        if not any(literal_holds(lit, env) for lit in clause):
            return False, f"clause {i} violated"
    return True, "ok"


def parse_value(v: Any) -> float | None:
    """Accept a JSON number or a ``float.hex`` string."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float.fromhex(v)
        except (ValueError, OverflowError):
            try:
                return float(v)
            except ValueError:
                return None
    return None


# -------------------------------------------------------------- helpers ----

def variables(formula: dict[str, Any]) -> list[str]:
    return [v["name"] for v in formula["variables"]]


def var_sorts(formula: dict[str, Any]) -> list[str]:
    return [v.get("sort", F64) for v in formula["variables"]]


def var_bounds(formula: dict[str, Any]) -> tuple[list[float], list[float]]:
    lo = [float(v["bounds"][0]) for v in formula["variables"]]
    hi = [float(v["bounds"][1]) for v in formula["variables"]]
    return lo, hi


def load_suite(path: str | Path) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data["formulas"]
    return data


def load_formula(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_result(path: str | Path, verdict: str, assignment: dict[str, float] | None = None, **extra: Any) -> None:
    out: dict[str, Any] = {"verdict": verdict}
    if assignment is not None:
        out["assignment"] = {k: float(v) for k, v in assignment.items()}
    out.update(extra)
    Path(path).write_text(json.dumps(out), encoding="utf-8")


def compile_expr(expr: Any, index: dict[str, int], var_sort: list[str], sort: str) -> Callable[[list[float]], float]:
    """Compile an expression to a closure over a value list (fast evaluation).

    Semantics are identical to :func:`eval_expr`.
    """
    if isinstance(expr, (int, float)) and not isinstance(expr, bool):
        c = to_sort(float(expr), sort)
        return lambda x: c
    if isinstance(expr, str):
        i = index[expr]
        if sort == F32 and var_sort[i] == F64:
            return lambda x: round32(x[i])
        return lambda x: x[i]
    op = expr["op"]
    if op == "const":
        c = to_sort(float(expr["value"]), sort)
        return lambda x: c
    if op == "var":
        return compile_expr(expr["name"], index, var_sort, sort)
    fs = [compile_expr(a, index, var_sort, sort) for a in expr.get("args", [])]
    f32 = sort == F32
    if op == "neg":
        f = fs[0]
        return lambda x: -f(x)
    if op == "abs":
        f = fs[0]
        return lambda x: abs(f(x))
    if op == "sqrt":
        f = fs[0]
        if f32:
            return lambda x: round32(_f64_sqrt(f(x)))
        return lambda x: _f64_sqrt(f(x))
    if op == "div":
        f, g = fs
        if f32:
            return lambda x: round32(_f64_div(f(x), g(x)))
        return lambda x: _f64_div(f(x), g(x))
    if op == "sub":
        f, g = fs
        if f32:
            return lambda x: round32(f(x) - g(x))
        return lambda x: f(x) - g(x)
    if op in ("add", "mul"):
        if len(fs) == 1:
            return fs[0]
        if len(fs) == 2:
            f, g = fs
            if op == "add":
                return (lambda x: round32(f(x) + g(x))) if f32 else (lambda x: f(x) + g(x))
            return (lambda x: round32(f(x) * g(x))) if f32 else (lambda x: f(x) * g(x))
        head, rest = fs[0], fs[1:]
        if op == "add":
            def fold_add(x: list[float]) -> float:
                acc = head(x)
                for g in rest:
                    acc = acc + g(x)
                    if f32:
                        acc = round32(acc)
                return acc
            return fold_add

        def fold_mul(x: list[float]) -> float:
            acc = head(x)
            for g in rest:
                acc = acc * g(x)
                if f32:
                    acc = round32(acc)
            return acc
        return fold_mul
    raise ValueError(f"unsupported op {op!r}")


def compile_formula(formula: dict[str, Any]):
    """Return ``(names, sorts, lo, hi, clauses)`` where each clause is a list of
    ``(left_fn, op, right_fn, sort)`` tuples over a value list."""
    names = variables(formula)
    sorts = var_sorts(formula)
    index = {n: i for i, n in enumerate(names)}
    lo, hi = var_bounds(formula)
    clauses = []
    for clause in formula["clauses"]:
        lits = []
        for lit in clause:
            sort = lit.get("sort", F64)
            lits.append((compile_expr(lit["left"], index, sorts, sort), lit["op"],
                         compile_expr(lit["right"], index, sorts, sort), sort))
        clauses.append(lits)
    return names, sorts, lo, hi, clauses
