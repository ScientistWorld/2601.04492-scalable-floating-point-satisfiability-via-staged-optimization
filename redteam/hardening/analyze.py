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


def load_details(dirs: list[Path]) -> dict[str, list[dict]]:
    """Later directories override earlier ones for the same solver name."""
    out = {}
    for res in dirs:
        for d in sorted(res.glob("*/details/*.json")):
            if d.parent.parent.name.startswith("train"):
                continue
            rows = json.loads(d.read_text())
            if rows:
                out[d.stem] = rows
    return out


def rebase(rows: list[dict], timings: dict, old_floor: float, new_caps: dict) -> list[dict]:
    """Re-apply budgets: new cap = new suite cap x the speed factor of the run."""
    out = []
    for r in rows:
        r = dict(r)
        old = round(max(old_floor, 1.5 * timings[r["id"]]), 3)
        factor = r["cap_s"] / old
        if abs(factor - 1.0) > 0.6:  # row already produced under the new caps
            factor = r["cap_s"] / new_caps[r["id"]]
        r["cap_s"] = new_caps[r["id"]] * factor
        if r["outcome"] not in NO_VERDICT and r["cpu_s"] > r["cap_s"]:
            r["outcome"] = "timeout"
        out.append(r)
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
    by_id = {r["id"]: r for r in ref}
    for a in rows:
        b = by_id[a["id"]]
        if a["experiment"] != exp or a["expected"] != "sat":
            continue
        va, vb = a["outcome"] == "valid_sat", b["outcome"] == "valid_sat"
        gain += va and not vb
        loss += vb and not va
    return gain, loss


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("results", nargs="+")
    ap.add_argument("--cap-scale", type=float, default=1.0)
    ap.add_argument("--rebase", nargs=3, metavar=("TIMINGS", "OLD_FLOOR", "SUITE"), default=None,
                    help="rescore rows produced under max(OLD_FLOOR, 1.5 T) budgets with SUITE's budgets")
    ap.add_argument("--skip", nargs="*", default=[], help="solver names produced under the new budgets")
    ap.add_argument("--reference", default="stagesat")
    args = ap.parse_args()
    det = {k: rescore(v, args.cap_scale) for k, v in load_details([Path(r) for r in args.results]).items()}
    if args.rebase:
        tim = json.loads(Path(args.rebase[0]).read_text())
        suite = json.loads(Path(args.rebase[2]).read_text())["formulas"]
        caps = {f["id"]: f["cpu_cap_s"] for f in suite}
        det = {k: (v if k in args.skip else rebase(v, tim, float(args.rebase[1]), caps)) for k, v in det.items()}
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
