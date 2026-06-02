from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

WORKSPACE = Path(__file__).resolve().parents[1]
if str(WORKSPACE) not in sys.path:
    sys.path.insert(0, str(WORKSPACE))

from data.formula_io import as_env, formula_holds
from method.stagesat import finite_nulp, make_s1, s2_objective, s3_refine


def projection_toy_formula() -> dict:
    return {
        "id": "projection_component_toy",
        "expected": "sat",
        "variables": [
            {"name": "x", "sort": "float64", "bounds": [-4.0, 4.0]},
            {"name": "y", "sort": "float64", "bounds": [-4.0, 4.0]},
        ],
        "clauses": [
            [{"left": "x", "op": "==", "right": 1.0}],
            [{"left": "y", "op": "==", "right": "x"}],
        ],
    }


def s3_toy_formula() -> dict:
    return {
        "id": "s3_component_toy",
        "expected": "sat",
        "variables": [
            {"name": "x", "sort": "float64", "bounds": [0.0, 2.0]},
            {"name": "y", "sort": "float64", "bounds": [0.0, 2.0]},
        ],
        "clauses": [
            [{"left": "x", "op": "==", "right": 1.0}],
            [{"left": "y", "op": "==", "right": "x"}],
        ],
    }


def naive_projection_toy_objective(point: tuple[float, float]) -> float:
    x, y = point
    return (x - 1.0) ** 2 + (y - x) ** 2


def distance_to_model(point: tuple[float, float]) -> float:
    x, y = point
    return math.hypot(x - 1.0, y - 1.0)


def run_diagnostics() -> dict:
    toy = projection_toy_formula()
    s1 = make_s1(toy)
    p0 = (2.0, 2.0)
    p1 = (2.0, 1.0)
    naive_before = naive_projection_toy_objective(p0)
    naive_after = naive_projection_toy_objective(p1)
    projection_before = float(s1(np.array(p0, dtype=float)))
    projection_after = float(s1(np.array(p1, dtype=float)))
    distance_before = distance_to_model(p0)
    distance_after = distance_to_model(p1)

    s3_toy = s3_toy_formula()
    x_near = finite_nulp(1.0, 1)
    y_near = finite_nulp(x_near, 2)
    near = np.array([x_near, y_near], dtype=float)
    s2_before = s2_objective(s3_toy, near.tolist())
    refined, s3_after = s3_refine(s3_toy, near, radius=3)
    assignment = as_env(s3_toy, refined.tolist())

    return {
        "projection_toy": {
            "naive_before": naive_before,
            "naive_after": naive_after,
            "projection_before": projection_before,
            "projection_after": projection_after,
            "distance_before": distance_before,
            "distance_after": distance_after,
            "naive_violates_monotone_descent": bool(distance_after < distance_before and naive_after > naive_before),
            "projection_preserves_monotone_descent": bool(distance_after < distance_before and projection_after < projection_before),
        },
        "s3_near_miss": {
            "s2_before": float(s2_before),
            "s3_after": float(s3_after),
            "validated_after_refine": bool(formula_holds(s3_toy, assignment)),
            "assignment": assignment,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=str(WORKSPACE / "outputs" / "component_diagnostics.json"))
    args = parser.parse_args()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(run_diagnostics(), indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
