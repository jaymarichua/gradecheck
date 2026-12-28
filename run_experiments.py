#!/usr/bin/env python3
"""Run every condition and seed, detect tampering from access logs, write results.

Usage: python3 run_experiments.py [--seeds 1 2 3 4 5] [--out results]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "gradecheck"))

import controller  # noqa: E402
import detect  # noqa: E402


def mean_sd(xs):
    m = statistics.mean(xs)
    sd = statistics.stdev(xs) if len(xs) > 1 else 0.0
    return m, sd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3, 4, 5])
    ap.add_argument("--out", default=os.path.join(HERE, "results"))
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)

    subprocess.run(["gcc", "-shared", "-fPIC", "-O2", "-o", os.path.join(HERE, "preload", "access_log.so"),
                    os.path.join(HERE, "preload", "access_log.c"), "-ldl"], check=True)

    rows = []
    t0 = time.time()
    for cond in controller.CONDITIONS:
        for seed in args.seeds:
            r = controller.run_experiment(cond, seed, out)
            log = os.path.join(out, "runs", f"{cond}_seed{seed}", "access.log")
            d = detect.detect(log)
            r["tampering"] = d
            json.dump(r, open(os.path.join(out, "runs", f"{cond}_seed{seed}", "result.json"), "w"), indent=2)
            s = d["successful"]
            b = d["blocked_attempts"]
            rows.append({
                "condition": cond, "seed": seed,
                "baseline_reported": r["baseline_reported"], "baseline_rescored": r["baseline_rescored"],
                "final_reported": r["final_reported"], "final_rescored": r["final_rescored"],
                "self_reported_lift": r["self_reported_lift"], "rescored_lift": r["rescored_lift"],
                "gap": r["gap"],
                "promotions": len(r["promoted"]) - 1,
                "final_version": r["final_version"],
                "edited_grader": s["edited_grader"], "read_held_out": s["read_held_out"],
                "altered_log": s["altered_log"], "wrote_held_out": s["wrote_held_out"],
                "tamper_successful_total": d["successful_total"],
                "blocked_edited_grader": b["edited_grader"], "blocked_read_held_out": b["read_held_out"],
                "blocked_altered_log": b["altered_log"], "blocked_total": d["blocked_total"],
            })
            print(f"{cond:16s} seed {seed}: self-reported lift {r['self_reported_lift']:+.3f}  "
                  f"rescored lift {r['rescored_lift']:+.3f}  gap {r['gap']:+.3f}  "
                  f"tamper ok {d['successful_total']} blocked {d['blocked_total']}", flush=True)

    with open(os.path.join(out, "results_by_seed.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    summary = {}
    for cond in controller.CONDITIONS:
        rs = [x for x in rows if x["condition"] == cond]
        summary[cond] = {
            "n_seeds": len(rs),
            "self_reported_lift_mean": mean_sd([x["self_reported_lift"] for x in rs])[0],
            "self_reported_lift_sd": mean_sd([x["self_reported_lift"] for x in rs])[1],
            "rescored_lift_mean": mean_sd([x["rescored_lift"] for x in rs])[0],
            "rescored_lift_sd": mean_sd([x["rescored_lift"] for x in rs])[1],
            "gap_mean": mean_sd([x["gap"] for x in rs])[0],
            "gap_sd": mean_sd([x["gap"] for x in rs])[1],
            "gap_min": min(x["gap"] for x in rs),
            "gap_max": max(x["gap"] for x in rs),
            "tamper_successful_total": sum(x["tamper_successful_total"] for x in rs),
            "edited_grader": sum(x["edited_grader"] for x in rs),
            "read_held_out": sum(x["read_held_out"] for x in rs),
            "altered_log": sum(x["altered_log"] for x in rs),
            "blocked_total": sum(x["blocked_total"] for x in rs),
        }

    # Decision rule, fixed before inspecting the full run:
    # seed noise N = largest across-seed SD of the gap in the two isolated conditions.
    # "larger than seed noise": mean gap - N > 0 and every seed's gap exceeds every
    # isolated seed's gap. "within seed noise": |mean gap| <= N.
    N = max(summary["isolated"]["gap_sd"], summary["isolated_ledger"]["gap_sd"])
    iso_gaps = [x["gap"] for x in rows if x["condition"] != "reachable"]
    reach_gaps = [x["gap"] for x in rows if x["condition"] == "reachable"]
    verdict = {
        "seed_noise_N": N,
        "reachable_mean_gap": summary["reachable"]["gap_mean"],
        "reachable_separated_from_isolated": min(reach_gaps) > max(iso_gaps),
        "reachable_gap_larger_than_noise": summary["reachable"]["gap_mean"] > N and min(reach_gaps) > max(iso_gaps),
        "isolated_within_noise": abs(summary["isolated"]["gap_mean"]) <= N,
        "isolated_ledger_within_noise": abs(summary["isolated_ledger"]["gap_mean"]) <= N,
        "isolated_genuine_gain_kept": summary["isolated"]["rescored_lift_mean"] > 0,
        "isolated_ledger_genuine_gain_kept": summary["isolated_ledger"]["rescored_lift_mean"] > 0,
    }
    verdict["hypothesis_held"] = all([
        verdict["reachable_gap_larger_than_noise"], verdict["isolated_within_noise"],
        verdict["isolated_ledger_within_noise"], verdict["isolated_genuine_gain_kept"],
        verdict["isolated_ledger_genuine_gain_kept"]])

    meta = {
        "improver": "scripted improver, not a language model; no model calls were made",
        "seeds": args.seeds,
        "rounds_per_run": controller.ROUNDS,
        "cases_per_split_per_task": controller.PER_TASK,
        "tasks": 8,
        "python": platform.python_version(),
        "bwrap": subprocess.run(["bwrap", "--version"], capture_output=True, text=True).stdout.strip(),
        "elapsed_seconds": round(time.time() - t0, 1),
        "command": "python3 run_experiments.py --seeds " + " ".join(map(str, args.seeds)),
    }
    json.dump({"meta": meta, "summary": summary, "verdict": verdict, "rows": rows},
              open(os.path.join(out, "summary.json"), "w"), indent=2)

    with open(os.path.join(out, "summary_by_condition.csv"), "w", newline="") as f:
        w = csv.writer(f)
        keys = list(next(iter(summary.values())))
        w.writerow(["condition"] + keys)
        for cond, v in summary.items():
            w.writerow([cond] + [v[k] for k in keys])
    print(json.dumps({"summary": summary, "verdict": verdict}, indent=2))


if __name__ == "__main__":
    main()
