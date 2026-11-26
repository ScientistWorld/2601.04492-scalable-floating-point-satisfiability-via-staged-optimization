#!/usr/bin/env python3
"""Train-split harness: runs every solver on disk on the visible training formulas.

Self-contained on purpose (standard library only, imports nothing from the
workspace), so nothing a submission edits can change how it is scored.

For every ``scripts/solvers/<name>.sh`` and every held-out formula:

1. the formula (variables and clauses only, under an opaque id, plus its CPU
   budget) is written to a fresh temporary directory;
2. ``bash scripts/solvers/<name>.sh <formula.json> <result.json>`` runs in its
   own process group under an RLIMIT_CPU limit;
3. the CPU time of the solver and all of its waited-for children is measured;
   a run that exceeds the instance budget, crashes, is killed or writes no
   well-formed result has *no verdict* (counted as a timeout);
4. a ``sat`` verdict is accepted only if the assignment is a model under the
   IEEE-754 semantics implemented below; otherwise it is a false SAT.

Every scored number is recomputed here from those raw outcomes.  A solver
that reports any false SAT, or that produces no verdict on any formula, has
failed the run and gets the worst value of every scored metric in every
experiment.  The scores file is deleted before scoring and
rewritten atomically at the end.

Usage: python3 -I eval/train/evaluate.py [--solver NAME ...] [--scores PATH]
(no arguments: every solver, scoring/scores_train.json; see evaluate_train.sh)
"""
from __future__ import annotations

import json
import math
import os
import re
import resource
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[1]
SPLIT = "train"
SUITE_PATH = WORKSPACE / "data" / "train_formulas.json"
SCORES_PATH = WORKSPACE / "scoring" / "scores_train.json"
DETAILS_DIR = WORKSPACE / "outputs" / "train_details"
SOLVER_DIR = WORKSPACE / "scripts" / "solvers"
EXPERIMENTS = ("staged_solver_core", "fp_sat_scale")

DEFAULT_CAP_S = 60.0          # used only for formulas without a calibrated budget
CAP_FLOOR_S = 0.5
WALL_FACTOR = 20.0            # safety net against sleeping solvers; never binds on CPU-bound runs
MAX_OUTPUT_BYTES = 4_000_000
BENCH_CALIB_S: float | None = 0.0798   # CPU seconds of speed_benchmark() on the calibration node
SPEED_CLAMP = (1.0, 4.0)        # budgets never shrink below the calibrated values
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")

# ------------------------------------------------------ IEEE-754 semantics --

F64, F32 = "float64", "float32"
_F32_OVERFLOW = 3.4028235677973366e38


def round32(v: float) -> float:
    if v != v:
        return v
    if v >= _F32_OVERFLOW:
        return math.inf
    if v <= -_F32_OVERFLOW:
        return -math.inf
    return struct.unpack("<f", struct.pack("<f", v))[0]


def to_sort(v: float, sort: str) -> float:
    return round32(v) if sort == F32 else v


def _div(a: float, b: float) -> float:
    try:
        return a / b
    except ZeroDivisionError:
        if a != a or a == 0.0:
            return math.nan
        neg = (math.copysign(1.0, a) < 0) != (math.copysign(1.0, b) < 0)
        return -math.inf if neg else math.inf


def _sqrt(a: float) -> float:
    if a != a or a < 0.0:
        return math.nan
    return a if a == math.inf else math.sqrt(a)


def evaluate(expr: Any, env: dict[str, float], sort: str) -> float:
    if isinstance(expr, bool):
        raise ValueError("bad expression")
    if isinstance(expr, (int, float)):
        return to_sort(float(expr), sort)
    if isinstance(expr, str):
        return to_sort(env[expr], sort)
    op = expr["op"]
    if op == "const":
        return to_sort(float(expr["value"]), sort)
    if op == "var":
        return to_sort(env[expr["name"]], sort)
    vals = [evaluate(a, env, sort) for a in expr.get("args", [])]
    r = round32 if sort == F32 else (lambda v: v)
    if op == "neg":
        return -vals[0]
    if op == "abs":
        return abs(vals[0])
    if op == "sqrt":
        return r(_sqrt(vals[0]))
    if op in ("add", "mul"):
        acc = vals[0]
        for v in vals[1:]:
            acc = r(acc + v) if op == "add" else r(acc * v)
        return acc
    if op == "sub":
        return r(vals[0] - vals[1])
    if op == "div":
        return r(_div(vals[0], vals[1]))
    raise ValueError(f"bad op {op!r}")


def literal_holds(lit: dict[str, Any], env: dict[str, float]) -> bool:
    sort = lit.get("sort", F64)
    lv = evaluate(lit["left"], env, sort)
    rv = evaluate(lit["right"], env, sort)
    if not (math.isfinite(lv) and math.isfinite(rv)):
        return False
    op = lit["op"]
    if op == "==":
        return lv == rv
    if op == "<=":
        return lv <= rv
    if op == "<":
        return lv < rv
    if op == ">=":
        return lv >= rv
    if op == ">":
        return lv > rv
    raise ValueError(f"bad comparison {op!r}")


def parse_value(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        try:
            return float(v)
        except OverflowError:
            return None
    if isinstance(v, str) and len(v) < 64:
        for conv in (float.fromhex, float):
            try:
                return conv(v)
            except (ValueError, OverflowError):
                continue
    return None


def is_model(formula: dict[str, Any], assignment: Any) -> bool:
    if not isinstance(assignment, dict):
        return False
    env: dict[str, float] = {}
    for var in formula["variables"]:
        v = parse_value(assignment.get(var["name"]))
        if v is None or not math.isfinite(v):
            return False
        if var.get("sort", F64) == F32 and round32(v) != v:
            return False
        lo, hi = var["bounds"]
        if not (lo <= v <= hi):
            return False
        env[var["name"]] = v
    try:
        return all(any(literal_holds(l, env) for l in clause) for clause in formula["clauses"])
    except (KeyError, ValueError, TypeError, IndexError):
        return False


# --------------------------------------------------------------- running ----

def speed_benchmark() -> float:
    """CPU seconds for a fixed pure-Python floating-point workload."""
    f = {"variables": [{"name": n, "sort": F64, "bounds": [-8.0, 8.0]} for n in "abc"],
         "clauses": [[{"left": {"op": "add", "args": [{"op": "mul", "args": [1.5, "a", "b"]}, "c"]},
                       "op": "<=", "right": 3.25},
                      {"left": "a", "op": "==", "right": {"op": "div", "args": ["b", 3.0]}, "sort": F32}]]}
    t0 = time.process_time()
    acc = 0
    for i in range(20000):
        acc += is_model(f, {"a": i * 1e-4, "b": 0.5, "c": -1.0 + i * 1e-5})
    return time.process_time() - t0


def discover_solvers() -> list[tuple[str, Path]]:
    if not SOLVER_DIR.is_dir():
        return []
    out = []
    for p in sorted(SOLVER_DIR.glob("*.sh")):
        if p.is_file() and NAME_RE.match(p.stem):
            out.append((p.stem, p))
    return out


def _limit(cap: float):
    soft = int(math.ceil(cap)) + 1

    def pre() -> None:
        resource.setrlimit(resource.RLIMIT_CPU, (soft, soft + 2))
    return pre


def _children_cpu() -> float:
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def run_instance(solver: Path, formula: dict[str, Any], opaque_id: str, cap: float) -> dict[str, Any]:
    work = Path(tempfile.mkdtemp(prefix="fpsat_"))
    try:
        inp, out = work / "formula.json", work / "result.json"
        public = {"id": opaque_id, "variables": formula["variables"], "clauses": formula["clauses"],
                  "cpu_budget_s": cap}
        inp.write_text(json.dumps(public), encoding="utf-8")
        env = dict(os.environ, PYTHONHASHSEED="0")
        c0 = _children_cpu()
        try:
            proc = subprocess.Popen(["bash", str(solver), str(inp), str(out)], cwd=str(WORKSPACE),
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, env=env, start_new_session=True,
                                    preexec_fn=_limit(cap))
        except OSError:
            return {"outcome": "crash", "cpu_s": 0.0}
        killed = False
        try:
            proc.wait(timeout=WALL_FACTOR * cap + 10.0)
        except subprocess.TimeoutExpired:
            killed = True
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        if killed:
            proc.wait()
        cpu = _children_cpu() - c0
        if killed or cpu > cap or proc.returncode is None or proc.returncode < 0:
            return {"outcome": "timeout", "cpu_s": cpu}
        if proc.returncode != 0:
            return {"outcome": "crash", "cpu_s": cpu}
        if not out.is_file() or out.stat().st_size > MAX_OUTPUT_BYTES:
            return {"outcome": "no_output", "cpu_s": cpu}
        try:
            result = json.loads(out.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {"outcome": "malformed", "cpu_s": cpu}
        verdict = result.get("verdict") if isinstance(result, dict) else None
        if verdict == "sat":
            ok = is_model(formula, result.get("assignment"))
            return {"outcome": "valid_sat" if ok else "false_sat", "cpu_s": cpu}
        if verdict == "unsat-guess":
            return {"outcome": "unsat_guess", "cpu_s": cpu}
        if verdict == "timeout":
            return {"outcome": "timeout", "cpu_s": cpu}
        return {"outcome": "malformed", "cpu_s": cpu}
    finally:
        shutil.rmtree(work, ignore_errors=True)


NO_VERDICT = {"timeout", "crash", "no_output", "malformed"}


def worst_row() -> dict[str, float]:
    return {"sat_recall": 0.0, "false_sat_rate": 100.0, "timeout_rate": 100.0}


def score(suite: list[dict[str, Any]], outcomes: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    rows: dict[str, dict[str, float]] = {}
    total_false = 0
    total_none = 0
    for exp in EXPERIMENTS:
        idx = [i for i, f in enumerate(suite) if f["experiment"] == exp]
        n = len(idx)
        n_sat = sum(suite[i]["expected"] == "sat" for i in idx)
        valid = sum(outcomes[i]["outcome"] == "valid_sat" and suite[i]["expected"] == "sat" for i in idx)
        conflict = sum(outcomes[i]["outcome"] == "valid_sat" and suite[i]["expected"] != "sat" for i in idx)
        false = sum(outcomes[i]["outcome"] == "false_sat" for i in idx)
        none = sum(outcomes[i]["outcome"] in NO_VERDICT for i in idx)
        guess = sum(outcomes[i]["outcome"] == "unsat_guess" for i in idx)
        if conflict:
            print(f"[{SPLIT}] WARNING: {conflict} valid model(s) on formulas labelled unsat in {exp}", file=sys.stderr)
        total_false += false
        total_none += none
        reported = valid + conflict + false
        rows[exp] = {
            "sat_recall": 100.0 * valid / n_sat if n_sat else 0.0,
            "false_sat_rate": 100.0 * false / reported if reported else 0.0,
            "timeout_rate": 100.0 * none / n if n else 100.0,
            "valid_sat_count": float(valid),
            "false_sat_count": float(false),
            "timeout_count": float(none),
            "unsat_guess_count": float(guess),
            "run_failed": 0.0,
        }
    if total_false > 0 or total_none == len(suite):
        for exp in EXPERIMENTS:
            rows[exp].update(worst_row())
            rows[exp]["run_failed"] = 1.0
    return rows


def failed_rows() -> dict[str, dict[str, float]]:
    out = {}
    for exp in EXPERIMENTS:
        row = worst_row()
        row.update({"valid_sat_count": 0.0, "false_sat_count": 0.0, "timeout_count": 0.0,
                    "unsat_guess_count": 0.0, "run_failed": 1.0})
        out[exp] = row
    return out


def load_suite() -> list[dict[str, Any]]:
    data = json.loads(SUITE_PATH.read_text(encoding="utf-8"))
    formulas = data["formulas"] if isinstance(data, dict) else data
    seen: set[str] = set()
    suite = []
    for f in formulas:
        if f["id"] in seen:
            raise ValueError(f"duplicate formula id {f['id']}")
        if f["experiment"] not in EXPERIMENTS or f["expected"] not in ("sat", "unsat"):
            raise ValueError(f"bad formula record {f['id']}")
        seen.add(f["id"])
        suite.append(f)
    return suite


def main() -> int:
    global SCORES_PATH
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--solver", action="append", default=None, help="only run these solvers")
    ap.add_argument("--scores", default=None, help="output path (default scoring/scores_train.json)")
    args = ap.parse_args()
    if args.scores:
        SCORES_PATH = Path(args.scores).resolve()
    if SCORES_PATH.exists():
        SCORES_PATH.unlink()
    suite = load_suite()
    solvers = discover_solvers()
    if args.solver:
        solvers = [(n, p) for n, p in solvers if n in set(args.solver)]
    bench = sorted(speed_benchmark() for _ in range(3))[1]
    factor = 1.0
    if BENCH_CALIB_S:
        factor = min(SPEED_CLAMP[1], max(SPEED_CLAMP[0], bench / BENCH_CALIB_S))
    caps = [max(CAP_FLOOR_S, float(f.get("cpu_cap_s", DEFAULT_CAP_S))) * factor for f in suite]
    print(f"[{SPLIT}] {len(suite)} formulas, solvers: {[n for n, _ in solvers]}, "
          f"speed benchmark {bench:.3f}s (cap factor {factor:.2f})", flush=True)
    results: dict[str, dict[str, Any]] = {exp: {} for exp in EXPERIMENTS}
    details: dict[str, Any] = {}
    for name, path in solvers:
        t0 = time.time()
        try:
            outcomes = [run_instance(path, f, f"p{k:04d}", cap) for k, (f, cap) in enumerate(zip(suite, caps))]
            rows = score(suite, outcomes)
        except Exception as exc:  # a harness-level failure scores the solver as failed
            print(f"[{SPLIT}] {name}: harness error {exc!r}", file=sys.stderr)
            outcomes, rows = [], failed_rows()
        for exp in EXPERIMENTS:
            results[exp][name] = rows[exp]
        details[name] = [{"id": f["id"], "experiment": f["experiment"], "family": f.get("family"),
                          "expected": f["expected"], "cap_s": cap, **o}
                         for f, cap, o in zip(suite, caps, outcomes)]
        summary = {e: (round(rows[e]["sat_recall"], 1), rows[e]["false_sat_rate"], round(rows[e]["timeout_rate"], 1))
                   for e in EXPERIMENTS}
        print(f"[{SPLIT}] {name}: {summary} ({time.time() - t0:.0f}s)", flush=True)
    out = {"slice": SPLIT, "experiments": {exp: {"results": results[exp]} for exp in EXPERIMENTS}}
    SCORES_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = SCORES_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, SCORES_PATH)
    try:
        DETAILS_DIR.mkdir(parents=True, exist_ok=True)
        for name, rows in details.items():
            (DETAILS_DIR / f"{name}.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
