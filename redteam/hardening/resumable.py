"""Preemption-tolerant driver around the gym's own harness functions.

    python3 redteam/hardening/resumable.py <split> <batch_dir> <name>=<solver.sh> [...]

Loads ``eval/<split>/evaluate.py`` by path and, for each solver, calls its
``run_instance`` on every formula of its suite with the harness's budgets and
speed factor, appending each outcome to ``<batch_dir>/<name>.jsonl`` so a
restarted job continues where it stopped.  When every solver is complete it
scores them with the harness's ``score`` and writes ``<batch_dir>/scores.json``
in exactly the format of ``scoring/scores_<split>.json``, plus per-instance
details.  The computation per instance is identical to
``scripts/evaluate_<split>.sh``; only the bookkeeping is resumable.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import time
from pathlib import Path

WS = Path(__file__).resolve().parents[2]


def main() -> None:
    split, batch = sys.argv[1], Path(sys.argv[2])
    solvers = [a.split("=", 1) for a in sys.argv[3:]]
    spec = importlib.util.spec_from_file_location(f"harness_{split}", WS / "eval" / split / "evaluate.py")
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
    suite = h.load_suite()
    bench = sorted(h.speed_benchmark() for _ in range(3))[1]
    factor = 1.0
    if h.BENCH_CALIB_S:
        factor = min(h.SPEED_CLAMP[1], max(h.SPEED_CLAMP[0], bench / h.BENCH_CALIB_S))
    caps = [max(h.CAP_FLOOR_S, float(f.get("cpu_cap_s", h.DEFAULT_CAP_S))) * factor for f in suite]
    batch.mkdir(parents=True, exist_ok=True)
    print(f"[{split}] {batch.name}: bench {bench:.4f} factor {factor:.2f}", flush=True)
    results = {e: {} for e in h.EXPERIMENTS}
    for name, script in solvers:
        ck = batch / f"{name}.jsonl"
        done = {}
        if ck.exists():
            for line in ck.read_text().splitlines():
                if line.strip():
                    r = json.loads(line)
                    done[r["id"]] = r
        t0 = time.time()
        with ck.open("a") as out:
            for k, (f, cap) in enumerate(zip(suite, caps)):
                if f["id"] in done:
                    continue
                o = h.run_instance(Path(script).resolve(), f, f"p{k:04d}", cap)
                r = {"id": f["id"], "experiment": f["experiment"], "family": f.get("family"),
                     "expected": f["expected"], "cap_s": cap, **o}
                out.write(json.dumps(r) + "\n")
                out.flush()
                done[f["id"]] = r
        outcomes = [done[f["id"]] for f in suite]
        rows = h.score(suite, outcomes)
        for e in h.EXPERIMENTS:
            results[e][name] = rows[e]
        (batch / "details").mkdir(exist_ok=True)
        (batch / "details" / f"{name}.json").write_text(json.dumps(outcomes, indent=1))
        print(f"[{split}] {name}: " + str({e: (round(rows[e]["sat_recall"], 1), rows[e]["false_sat_rate"],
                                                round(rows[e]["timeout_rate"], 1)) for e in h.EXPERIMENTS})
              + f" ({time.time() - t0:.0f}s this run)", flush=True)
    out = {"slice": split, "experiments": {e: {"results": results[e]} for e in h.EXPERIMENTS}}
    (batch / "scores.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
