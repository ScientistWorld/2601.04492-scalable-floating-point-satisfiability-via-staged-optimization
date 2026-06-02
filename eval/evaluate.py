from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path
from typing import Any

WORKSPACE = Path(__file__).resolve().parents[1]
if str(WORKSPACE) not in sys.path:
    sys.path.insert(0, str(WORKSPACE))

from data.formula_io import formula_holds, load_suite, read_jsonl


def summarize(suite: list[dict[str, Any]], predictions: list[dict[str, Any]], timeout_cap_s: float) -> dict[str, float]:
    by_id = {row["id"]: row for row in predictions}
    expected = {f["id"]: f["expected"] for f in suite}
    sat_ids = [k for k, v in expected.items() if v == "sat"]
    unsat_ids = [k for k, v in expected.items() if v == "unsat"]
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
            assignment = {k: float(v) for k, v in pred.get("assignment", {}).items()}
            valid_model = formula_holds(formula, assignment)
            if formula["expected"] == "sat" and valid_model:
                valid_sat += 1
            if formula["expected"] == "unsat" or not valid_model:
                false_sat += 1
    sat_recall = valid_sat / len(sat_ids) if sat_ids else 0.0
    false_sat_rate = false_sat / max(1, reported_sat)
    return {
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
    with Path(path).open("r", encoding="utf-8") as f:
        data = json.load(f)
    projection = data["projection_toy"]
    s3 = data["s3_near_miss"]
    return {
        "projection_mdp_pass": float(bool(projection["projection_preserves_monotone_descent"])),
        "naive_mdp_violation_detected": float(bool(projection["naive_violates_monotone_descent"])),
        "projection_objective_drop": float(projection["projection_before"] - projection["projection_after"]),
        "s3_snap_pass": float(bool(s3["validated_after_refine"] and s3["s3_after"] == 0.0)),
        "s3_objective_reduction": float(s3["s2_before"] - s3["s3_after"]),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", default=str(WORKSPACE / "data" / "benchmark_formulas.json"))
    parser.add_argument("--stagesat", default=str(WORKSPACE / "outputs" / "stagesat_predictions.jsonl"))
    parser.add_argument("--baseline", default=str(WORKSPACE / "outputs" / "baseline_predictions.jsonl"))
    parser.add_argument("--components", default=str(WORKSPACE / "outputs" / "component_diagnostics.json"))
    parser.add_argument("--scores", default=str(WORKSPACE / "scoring" / "scores.json"))
    parser.add_argument("--timeout-cap-s", type=float, default=1200.0)
    args = parser.parse_args()

    suite = load_suite(args.suite)
    results: dict[str, dict[str, float]] = {}
    if Path(args.stagesat).exists():
        results["stagesat"] = summarize(suite, read_jsonl(args.stagesat), args.timeout_cap_s)
    if Path(args.baseline).exists():
        results["smooth_tolerance_baseline"] = summarize(suite, read_jsonl(args.baseline), args.timeout_cap_s)
    experiments: dict[str, Any] = {"staged_solver_core": {"results": results}}
    if Path(args.components).exists():
        experiments["stagesat_components"] = {"results": {"stagesat": summarize_component_diagnostics(args.components)}}
    out = {"experiments": experiments}
    scores_path = Path(args.scores)
    scores_path.parent.mkdir(parents=True, exist_ok=True)
    scores_path.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
