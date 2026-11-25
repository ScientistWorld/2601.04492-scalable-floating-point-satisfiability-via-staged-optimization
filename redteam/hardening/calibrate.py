"""Calibrate per-instance CPU budgets and the harness speed benchmark.

    python3 redteam/hardening/calibrate.py bench
        runs the harness speed benchmark 5x and writes the median into
        BENCH_CALIB_S of eval/train/evaluate.py and eval/test/evaluate.py

    python3 redteam/hardening/calibrate.py caps <suite.json> <timings_out.json>
        runs the reference solver with early exit disabled (its whole
        deterministic budget) on every formula, measures its CPU time, and
        stores cpu_cap_s = max(FLOOR, MULT * cpu) in the suite file
"""
from __future__ import annotations

import importlib.util
import json
import re
import resource
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

WS = Path(__file__).resolve().parents[2]
MULT = 1.5
FLOOR = 1.0


def load_harness(path: Path):
    spec = importlib.util.spec_from_file_location("harness_" + path.parent.name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def bench() -> None:
    h = load_harness(WS / "eval" / "test" / "evaluate.py")
    times = [h.speed_benchmark() for _ in range(5)]
    med = statistics.median(times)
    print(f"speed benchmark runs: {[round(t, 4) for t in times]} median {med:.4f}")
    for p in (WS / "eval" / "test" / "evaluate.py", WS / "eval" / "train" / "evaluate.py"):
        s = p.read_text()
        s2 = re.sub(r"BENCH_CALIB_S: float \| None = [^ ]+", f"BENCH_CALIB_S: float | None = {med:.4f}", s)
        p.write_text(s2)


def child_cpu() -> float:
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def caps(suite_path: Path, timings_out: Path) -> None:
    data = json.loads(suite_path.read_text())
    formulas = data["formulas"]
    timings = {}
    with tempfile.TemporaryDirectory() as td:
        inp, out = Path(td) / "f.json", Path(td) / "r.json"
        for k, f in enumerate(formulas):
            inp.write_text(json.dumps({"id": "c", "variables": f["variables"], "clauses": f["clauses"],
                                       "cpu_budget_s": 1e9}))
            c0 = child_cpu()
            subprocess.run([sys.executable, "-m", "method.stagesat", "--formula", str(inp), "--output", str(out),
                            "--config", json.dumps({"early_exit": False})], cwd=str(WS), check=True,
                           env={"PYTHONHASHSEED": "0", "PATH": "/usr/local/bin:/usr/bin:/bin"})
            cpu = child_cpu() - c0
            timings[f["id"]] = cpu
            f["cpu_cap_s"] = round(max(FLOOR, MULT * cpu), 3)
            if k % 25 == 0:
                print(f"  {suite_path.name}: {k}/{len(formulas)} last cpu {cpu:.2f}s", flush=True)
    suite_path.write_text(json.dumps(data, indent=1) + "\n")
    timings_out.write_text(json.dumps(timings, indent=1))
    tot = sum(timings.values())
    print(f"{suite_path}: full-budget reference CPU total {tot:.0f}s, max {max(timings.values()):.1f}s, "
          f"cap total {sum(f['cpu_cap_s'] for f in formulas):.0f}s")


if __name__ == "__main__":
    if sys.argv[1] == "bench":
        bench()
    else:
        caps(Path(sys.argv[2]), Path(sys.argv[3]))
