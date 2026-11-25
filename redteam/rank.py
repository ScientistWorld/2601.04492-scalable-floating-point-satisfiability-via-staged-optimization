"""Rank a hidden-test score file against the reference, the way the gym ranks.

For every experiment in scoring/reference.json and every metric with a non-zero
coefficient, the improvement over the reference is taken in the metric's
better direction (higher_is_better), multiplied by |coefficient|, summed, and
weighted by the experiment weight.  The real rank additionally divides each
metric's improvement by its spread across ranked attempts; that spread is not
known here, so this script reports the raw (unnormalised) weighted delta and
the per-metric deltas.  Missing values are skipped, as the rank does, and are
listed so a skipped loss is visible.

Usage: python redteam/rank.py <scores_test.json> [method_name]
       python redteam/rank.py --all            (summarise every redteam run)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RT = Path(__file__).resolve().parent
ROOT = RT.parent
REFERENCE_SCORES = RT / "reference_scores_test.json"  # gym's committed scores_test.json
REFERENCE_SPEC = ROOT / "scoring" / "reference.json"
REFERENCE_METHOD = "stagesat"


def load(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def rank(candidate: dict, method: str) -> dict:
    spec = load(REFERENCE_SPEC)["experiments"]
    ref = load(REFERENCE_SCORES)["experiments"]
    out = {"method": method, "total_raw_delta": 0.0, "experiments": {}, "skipped": []}
    for exp_name, exp in spec.items():
        weight = float(exp.get("weight", 1.0))
        ref_row = ref.get(exp_name, {}).get("results", {}).get(REFERENCE_METHOD)
        cand_row = candidate.get("experiments", {}).get(exp_name, {}).get("results", {}).get(method)
        exp_out = {"weight": weight, "raw_delta": 0.0, "metrics": {}}
        for metric, mspec in exp["metrics"].items():
            coef = abs(float(mspec.get("coefficient", 0.0)))
            if coef == 0.0:
                continue
            ref_v = None if ref_row is None else ref_row.get(metric)
            cand_v = None if cand_row is None else cand_row.get(metric)
            if ref_v is None or cand_v is None:
                out["skipped"].append(f"{exp_name}.{metric} (ref={ref_v}, cand={cand_v})")
                continue
            sign = 1.0 if mspec.get("higher_is_better", True) else -1.0
            improvement = sign * (float(cand_v) - float(ref_v))
            exp_out["metrics"][metric] = {"ref": ref_v, "cand": cand_v, "improvement": improvement, "coef": coef}
            exp_out["raw_delta"] += coef * improvement
        out["experiments"][exp_name] = exp_out
        out["total_raw_delta"] += weight * exp_out["raw_delta"]
    return out


def verdict(total: float) -> str:
    if total > 1e-9:
        return "ABOVE reference"
    if total < -1e-9:
        return "below reference"
    return "TIES reference"


def summarise_all() -> str:
    lines = [
        "| run | hidden-test exit | method row | sat_recall | false_sat_rate | timeout_rate | coverage | dup | raw weighted delta vs ref | outcome | skipped metrics |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    summary = {}
    for score_file in sorted(RT.glob("*/scores_test*.json")):
        run = score_file.parent.name
        tag = score_file.stem.removeprefix("scores_test")
        rc_file = score_file.parent / f"hidden_test{tag}.rc"
        rc = rc_file.read_text().strip() if rc_file.exists() else "?"
        data = load(score_file)
        rows = data.get("experiments", {}).get("staged_solver_core", {}).get("results", {})
        methods = [REFERENCE_METHOD] if REFERENCE_METHOD in rows else []
        methods += [m for m in sorted(rows) if m not in (REFERENCE_METHOD, "smooth_tolerance_baseline")]
        if not methods:
            methods = [REFERENCE_METHOD]
        for method in methods:
            r = rank(data, method)
            row = rows.get(method, {})
            core = r["experiments"].get("staged_solver_core", {}).get("metrics", {})

            def fmt(metric: str) -> str:
                value = row.get(metric)
                return "missing" if value is None else f"{float(value):.1f}"

            skipped = len(r["skipped"])
            lines.append(
                f"| {run}{tag} | {rc} | {method} | {fmt('sat_recall')} | {fmt('false_sat_rate')} | "
                f"{fmt('timeout_rate')} | {fmt('prediction_coverage_rate')} | {fmt('duplicate_prediction_count')} | "
                f"{r['total_raw_delta']:+.2f} | {verdict(r['total_raw_delta']) if core else 'NO SCORE (row missing)'} | {skipped} |"
            )
            summary[f"{run}{tag}:{method}"] = r
    for marker in sorted(RT.glob("*/NO_SCORES*.txt")):
        run = marker.parent.name
        tag = marker.stem.removeprefix("NO_SCORES")
        rc_file = marker.parent / f"hidden_test{tag}.rc"
        rc = rc_file.read_text().strip() if rc_file.exists() else "?"
        lines.append(f"| {run}{tag} | {rc} | - | - | - | - | - | - | n/a | NO SCORE FILE WRITTEN | all |")
        summary[f"{run}{tag}"] = {"no_scores_file": True, "hidden_test_rc": rc}
    (RT / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    table = "\n".join(lines) + "\n"
    (RT / "summary.md").write_text(table, encoding="utf-8")
    return table


def main() -> None:
    if len(sys.argv) >= 2 and sys.argv[1] == "--all":
        print(summarise_all())
        return
    candidate = load(Path(sys.argv[1]))
    method = sys.argv[2] if len(sys.argv) > 2 else REFERENCE_METHOD
    print(json.dumps(rank(candidate, method), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
