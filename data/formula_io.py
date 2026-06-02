from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_suite(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("Formula suite must be a JSON list")
    return data


def write_jsonl(path: str | Path, rows: list[dict[str, Any]]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True) + "\n")


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def variables(formula: dict[str, Any]) -> list[str]:
    return [v["name"] for v in formula["variables"]]


def var_bounds(formula: dict[str, Any]) -> tuple[list[float], list[float]]:
    lo: list[float] = []
    hi: list[float] = []
    for var in formula["variables"]:
        bounds = var.get("bounds", [-10.0, 10.0])
        lo.append(float(bounds[0]))
        hi.append(float(bounds[1]))
    return lo, hi


def as_env(formula: dict[str, Any], x: list[float]) -> dict[str, float]:
    return dict(zip(variables(formula), [float(v) for v in x], strict=True))


def eval_expr(expr: Any, env: dict[str, float]) -> float:
    if isinstance(expr, (int, float)):
        return float(expr)
    if isinstance(expr, str):
        return float(env[expr])
    op = expr["op"]
    args = expr.get("args", [])
    if op == "const":
        return float(expr["value"])
    if op == "var":
        return float(env[expr["name"]])
    if op == "neg":
        return -eval_expr(args[0], env)
    if op == "add":
        return sum(eval_expr(a, env) for a in args)
    if op == "sub":
        return eval_expr(args[0], env) - eval_expr(args[1], env)
    if op == "mul":
        out = 1.0
        for arg in args:
            out *= eval_expr(arg, env)
        return out
    if op == "div":
        denom = eval_expr(args[1], env)
        if denom == 0.0:
            return float("nan")
        return eval_expr(args[0], env) / denom
    raise ValueError(f"Unsupported expression op: {op}")


def literal_holds(lit: dict[str, Any], env: dict[str, float]) -> bool:
    left = eval_expr(lit["left"], env)
    right = eval_expr(lit["right"], env)
    if not (left == left and right == right):
        return False
    op = lit["op"]
    if op == "==":
        return left == right
    if op == "<=":
        return left <= right
    if op == "<":
        return left < right
    if op == ">=":
        return left >= right
    if op == ">":
        return left > right
    raise ValueError(f"Unsupported literal op: {op}")


def formula_holds(formula: dict[str, Any], assignment: dict[str, float]) -> bool:
    return all(any(literal_holds(lit, assignment) for lit in clause) for clause in formula["clauses"])
