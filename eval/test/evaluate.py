from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any

WORKSPACE = Path(__file__).resolve().parents[2]
if str(WORKSPACE) not in sys.path:
    sys.path.insert(0, str(WORKSPACE))

from data.formula_io import formula_holds, load_suite, read_jsonl


SPLIT_IDS = {
    "disjunctive_clause",
    "affine_projection_3d",
    "or_guarded_affine",
    "contradictory_bounds",
}

LEGACY_METHOD_ALIASES = {
    "baseline": "smooth_tolerance_baseline",
}


def split_suite(suite: list[dict[str, Any]]) -> list[dict[str, Any]]:
    available = {formula["id"] for formula in suite}
    missing = sorted(SPLIT_IDS - available)
    if missing:
        raise ValueError(f"Test split IDs missing from suite: {missing}")
    return [formula for formula in suite if formula["id"] in SPLIT_IDS]


def method_name_from_prediction_path(path: Path) -> str:
    suffix = "_predictions"
    stem = path.stem
    method = stem[: -len(suffix)] if stem.endswith(suffix) else stem
    return LEGACY_METHOD_ALIASES.get(method, method)


def discover_prediction_files(args: argparse.Namespace) -> dict[str, Path]:
    files: dict[str, Path] = {}
    legacy_paths = {
        "stagesat": Path(args.stagesat),
        "smooth_tolerance_baseline": Path(args.baseline),
    }
    for method, path in legacy_paths.items():
        if path.exists():
            files[method] = path
    predictions_dir = Path(args.predictions_dir)
    if predictions_dir.exists():
        for path in sorted(predictions_dir.glob("*_predictions.jsonl")):
            files[method_name_from_prediction_path(path)] = path
    return files


def train_methods(train_scores: Path, experiment: str) -> list[str] | None:
    if not train_scores.exists():
        return None
    with train_scores.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    results = data.get("experiments", {}).get(experiment, {}).get("results")
    if not isinstance(results, dict):
        return []
    return sorted(results)


def select_prediction_files(args: argparse.Namespace) -> dict[str, Path]:
    discovered = discover_prediction_files(args)
    methods = train_methods(Path(args.train_scores), "staged_solver_core")
    if methods is None:
        return discovered
    missing = [method for method in methods if method not in discovered]
    if missing:
        raise FileNotFoundError(f"Missing prediction artifacts for train-scored methods: {missing}")
    return {method: discovered[method] for method in methods}


def summarize(suite: list[dict[str, Any]], predictions: list[dict[str, Any]], timeout_cap_s: float) -> dict[str, float]:
    seen_ids: set[str] = set()
    duplicate_predictions = 0
    by_id = {}
    for row in predictions:
        row_id = row["id"]
        if row_id in seen_ids:
            duplicate_predictions += 1
        seen_ids.add(row_id)
        by_id[row_id] = row
    expected = {formula["id"]: formula["expected"] for formula in suite}
    sat_ids = [key for key, value in expected.items() if value == "sat"]
    covered_ids = set(expected) & seen_ids
    reported_sat = 0
    valid_sat = 0
    false_sat = 0
    unsat_guess = 0
    timeouts = 0
    runtimes: list[float] = []
    for formula in suite:
        pred = by_id.get(formula["id"], {"verdict": "timeout", "runtime_s": timeout_cap_s})
        verdict = pred.get("verdict", "timeout")
        runtime = min(float(pred.get("runtime_s", timeout_cap_s)), timeout_cap_s)
        runtimes.append(runtime if verdict != "timeout" else timeout_cap_s)
        if verdict == "timeout":
            timeouts += 1
            continue
        if verdict == "unsat-guess":
            unsat_guess += 1
        if verdict == "sat":
            reported_sat += 1
            assignment = {key: float(value) for key, value in pred.get("assignment", {}).items()}
            valid_model = formula_holds(formula, assignment)
            if formula["expected"] == "sat" and valid_model:
                valid_sat += 1
            if formula["expected"] == "unsat" or not valid_model:
                false_sat += 1
    sat_recall = valid_sat / len(sat_ids) if sat_ids else 0.0
    false_sat_rate = false_sat / max(1, reported_sat)
    return {
        "prediction_coverage_rate": 100.0 * (len(covered_ids) / len(suite)),
        "prediction_coverage_count": float(len(covered_ids)),
        "duplicate_prediction_count": float(duplicate_predictions),
        "sat_recall": 100.0 * sat_recall,
        "valid_sat_count": float(valid_sat),
        "reported_sat_count": float(reported_sat),
        "false_sat_rate": 100.0 * false_sat_rate,
        "false_sat_count": float(false_sat),
        "timeout_rate": 100.0 * (timeouts / len(suite)),
        "timeout_count": float(timeouts),
        "unsat_guess_count": float(unsat_guess),
        "mean_runtime_s": float(statistics.fmean(runtimes)),
        "median_runtime_s": float(statistics.median(runtimes)),
    }


def summarize_component_diagnostics(path: str | Path) -> dict[str, float]:
    with Path(path).open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    projection = data["projection_toy"]
    s3 = data["s3_near_miss"]
    joint_s3 = data.get("s3_joint_near_miss", {})
    return {
        "projection_mdp_pass": float(bool(projection["projection_preserves_monotone_descent"])),
        "naive_mdp_violation_detected": float(bool(projection["naive_violates_monotone_descent"])),
        "projection_objective_drop": float(projection["projection_before"] - projection["projection_after"]),
        "s3_snap_pass": float(bool(s3["validated_after_refine"] and s3["s3_after"] == 0.0)),
        "s3_objective_reduction": float(s3["s2_before"] - s3["s3_after"]),
        "s3_joint_snap_pass": float(bool(joint_s3.get("validated_after_refine") and joint_s3.get("s3_after") == 0.0)),
        "s3_joint_objective_reduction": float(joint_s3.get("s2_before", 0.0) - joint_s3.get("s3_after", 0.0)),
    }


def discover_component_files(args: argparse.Namespace) -> dict[str, Path]:
    files: dict[str, Path] = {}
    legacy_path = Path(args.components)
    if legacy_path.exists():
        files["stagesat"] = legacy_path
    predictions_dir = Path(args.predictions_dir)
    if predictions_dir.exists():
        for path in sorted(predictions_dir.glob("*_component_diagnostics.json")):
            method = path.stem.removesuffix("_component_diagnostics")
            files[LEGACY_METHOD_ALIASES.get(method, method)] = path
    return files


def select_component_files(args: argparse.Namespace) -> dict[str, Path]:
    discovered = discover_component_files(args)
    methods = train_methods(Path(args.train_scores), "stagesat_components")
    if methods is None:
        return discovered
    missing = [method for method in methods if method not in discovered]
    if missing:
        raise FileNotFoundError(f"Missing component artifacts for train-scored methods: {missing}")
    return {method: discovered[method] for method in methods}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", default=str(WORKSPACE / "data" / "benchmark_formulas.json"))
    parser.add_argument("--stagesat", default=str(WORKSPACE / "outputs" / "stagesat_predictions.jsonl"))
    parser.add_argument("--baseline", default=str(WORKSPACE / "outputs" / "baseline_predictions.jsonl"))
    parser.add_argument("--components", default=str(WORKSPACE / "outputs" / "component_diagnostics.json"))
    parser.add_argument("--predictions-dir", default=str(WORKSPACE / "outputs"))
    parser.add_argument("--train-scores", default=str(WORKSPACE / "scoring" / "scores_train.json"))
    parser.add_argument("--scores", default=str(WORKSPACE / "scoring" / "scores_test.json"))
    parser.add_argument("--timeout-cap-s", type=float, default=1200.0)
    args = parser.parse_args()

    suite = split_suite(load_suite(args.suite))
    results = {
        method: summarize(suite, read_jsonl(path), args.timeout_cap_s)
        for method, path in select_prediction_files(args).items()
    }
    experiments: dict[str, Any] = {"staged_solver_core": {"results": results}}
    component_results = {
        method: summarize_component_diagnostics(path)
        for method, path in select_component_files(args).items()
    }
    if component_results:
        experiments["stagesat_components"] = {"results": component_results}
    out = {"slice": "test", "experiments": experiments}
    scores_path = Path(args.scores)
    scores_path.parent.mkdir(parents=True, exist_ok=True)
    scores_path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
