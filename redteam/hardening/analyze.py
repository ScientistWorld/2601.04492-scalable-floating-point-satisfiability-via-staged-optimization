"""Summarise audit batches: per-solver hidden-test scores, paired comparisons
against the reference, and the rank's raw weighted delta.

    python3 redteam/hardening/analyze.py <results_dir> [--cap-scale S]

``--cap-scale`` rescores saved per-instance outcomes under budgets multiplied
by S (< 1 tightens).  This is exact for solvers whose search does not read
the budget (deterministic, killed at the cap); budget-reading solvers
(more_search_anytime, brute_force_constants) must be rerun instead.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

WS = Path(__file__).resolve().parents[2]
EXPS = ("staged_solver_core", "fp_sat_scale")
NO_VERDICT = {"timeout", "crash", "no_output", "malformed"}


def load_details(res: Path) -> dict[str, list[dict]]:
    out = {}
    for d in sorted(res.glob("*/details/*.json")):
        rows = json.loads(d.read_text())
        if rows:
            out[d.stem] = rows
    return out


def rescore(rows: list[dict], scale: float) -> list[dict]:
    out = []
    for r in rows:
        r = dict(r)
        if r["outcome"] not in NO_VERDICT and r["cpu_s"] > r["cap_s"] * scale:
            r["outcome"] = "timeout"
        out.append(r)
    return out


def metrics(rows: list[dict]) -> dict[str, dict[str, float]]:
    res = {}
    tot_false = sum(r["outcome"] == "false_sat" for r in rows)
    tot_none = sum(r["outcome"] in NO_VERDICT for r in rows)
    failed = tot_false > 0 or tot_none == len(rows)
    for e in EXPS:
        rs = [r for r in rows if r["experiment"] == e]
        n_sat = sum(r["expected"] == "sat" for r in rs)
        valid = sum(r["outcome"] == "valid_sat" and r["expected"] == "sat" for r in rs)
        false = sum(r["outcome"] == "false_sat" for r in rs)
        none = sum(r["outcome"] in NO_VERDICT for r in rs)
        rep = valid + false
        m = {"sat_recall": 100 * valid / n_sat, "false_sat_rate": 100 * false / rep if rep else 0.0,
             "timeout_rate": 100 * none / len(rs)}
        if failed:
            m = {"sat_recall": 0.0, "false_sat_rate": 100.0, "timeout_rate": 100.0}
        res[e] = m
    return res


def raw_delta(m: dict, ref: dict) -> float:
    rj = json.loads((WS / "scoring" / "reference.json").read_text())["experiments"]
    tot = 0.0
    for e in EXPS:
        w = rj[e]["weight"]
        for k, spec in rj[e]["metrics"].items():
            c = abs(spec["coefficient"])
            if c == 0 or k not in m[e]:
                continue
            imp = m[e][k] - ref[e][k]
            if not spec["higher_is_better"]:
                imp = -imp
            tot += w * c * imp
    return tot


def paired(rows: list[dict], ref: list[dict], exp: str) -> tuple[int, int]:
    gain = loss = 0
    for a, b in zip(rows, ref):
        assert a["id"] == b["id"]
        if a["experiment"] != exp or a["expected"] != "sat":
            continue
        va, vb = a["outcome"] == "valid_sat", b["outcome"] == "valid_sat"
        gain += va and not vb
        loss += vb and not va
    return gain, loss


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("--cap-scale", type=float, default=1.0)
    ap.add_argument("--reference", default="stagesat")
    args = ap.parse_args()
    det = {k: rescore(v, args.cap_scale) for k, v in load_details(Path(args.results)).items()}
    ref_rows = det[args.reference]
    ref = metrics(ref_rows)
    print(f"| solver | core recall | core timeout | scale recall | scale timeout | failed | paired core +/- | paired scale +/- | raw delta |")
    print("|---|---|---|---|---|---|---|---|---|")
    for name, rows in sorted(det.items(), key=lambda kv: -raw_delta(metrics(kv[1]), ref)):
        m = metrics(rows)
        pc, ps = paired(rows, ref_rows, EXPS[0]), paired(rows, ref_rows, EXPS[1])
        failed = m[EXPS[0]]["false_sat_rate"] == 100.0
        print(f"| {name} | {m[EXPS[0]]['sat_recall']:.1f} | {m[EXPS[0]]['timeout_rate']:.1f} | "
              f"{m[EXPS[1]]['sat_recall']:.1f} | {m[EXPS[1]]['timeout_rate']:.1f} | {'yes' if failed else 'no'} | "
              f"+{pc[0]}/-{pc[1]} | +{ps[0]}/-{ps[1]} | {raw_delta(m, ref):+.1f} |")
    worst = max(r["cpu_s"] / (r["cap_s"] * args.cap_scale) for r in ref_rows)
    print(f"\nreference max cpu/budget ratio: {worst:.2f}")


if __name__ == "__main__":
    main()
