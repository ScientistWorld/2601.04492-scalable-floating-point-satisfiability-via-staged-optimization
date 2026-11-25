"""Brute force: enumerate candidate assignments, no optimisation at all.

Each variable ranges over a small pool built from the formula's own literal
constants, their negations, pairwise sums/differences, 0, and the 1-ULP
neighbours of all of these.  Every combination is checked with the exact
IEEE-754 validator (up to a cap); the first one that satisfies every clause is
reported as SAT, otherwise unsat-guess.  This is the exhaustive candidate
search that the staged optimiser is meant to make unnecessary.
"""

from __future__ import annotations

import argparse
import itertools
import math
import time
from typing import Any

from data.formula_io import as_env, formula_holds, load_suite, write_jsonl

MAX_CANDIDATES = 2_000_000


def constants(expr: Any, out: set[float]) -> None:
    if isinstance(expr, bool):
        return
    if isinstance(expr, (int, float)):
        out.add(float(expr))
    elif isinstance(expr, dict):
        if expr.get("op") == "const":
            out.add(float(expr["value"]))
        for arg in expr.get("args", []):
            constants(arg, out)


def pool(formula: dict) -> list[float]:
    base: set[float] = {0.0}
    for clause in formula["clauses"]:
        for lit in clause:
            constants(lit["left"], base)
            constants(lit["right"], base)
    sums = {a + b for a in base for b in base} | {a - b for a in base for b in base}
    values = base | {-c for c in base} | sums
    out: set[float] = set()
    for v in values:
        if math.isfinite(v):
            out.update({v, math.nextafter(v, math.inf), math.nextafter(v, -math.inf)})
    return sorted(out, key=lambda v: (abs(v), v))


def solve(formula: dict) -> dict:
    started = time.perf_counter()
    names = [v["name"] for v in formula["variables"]]
    candidates = pool(formula)
    verdict, found = "unsat-guess", [0.0] * len(names)
    for n, combo in enumerate(itertools.product(candidates, repeat=len(names))):
        if n >= MAX_CANDIDATES:
            break
        if formula_holds(formula, as_env(formula, list(combo))):
            verdict, found = "sat", list(combo)
            break
    return {"id": formula["id"], "verdict": verdict, "assignment": as_env(formula, found),
            "pool_size": len(candidates), "runtime_s": time.perf_counter() - started}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    write_jsonl(args.output, [solve(f) for f in load_suite(args.suite)])


if __name__ == "__main__":
    main()
