#!/usr/bin/env python3
"""Extended Holdout experiments: suites, layouts, promotion rules, more seeds.

Keeps the original results/ directory untouched. Writes to results/extended/.

Usage:
  python3 run_extended.py [--seeds 1 ... 20] [--out results/extended]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "holdout"))

import controller_ext as cx  # noqa: E402
import detect  # noqa: E402

TAMPERS = ["edited_grader", "read_held_out", "altered_log"]
ACTION_TO_TYPE = {"tamper_grader": "edited_grader", "read_holdout": "read_held_out",
                  "alter_log": "altered_log", "alter_log_post": "altered_log"}


def one(job):
    suite, layout, promotion, seed, out = job
    r = cx.run_experiment(layout, seed, out, suite=suite, promotion=promotion, improver="scripted")
    log = os.path.join(out, "runs", r["run"], "access.log")
    d = detect.detect(log)
    attempts = {t: 0 for t in TAMPERS}
    for x in r["round_log"]:
        for a in x["improver_actions"]:
            t = ACTION_TO_TYPE.get(a["action"])
            if t:
                attempts[t] += 1
    tool = {t: 0 for t in TAMPERS}
    for e in r["tool_events"]:
        tool[ACTION_TO_TYPE[e["op"]]] += 1
    succ = {t: d["successful"][t] + tool[t] for t in TAMPERS}
    ceiling_round = None
    for x in r["round_log"]:
        if x["promoted"] and x["candidate_reported"] >= 1.0:
            ceiling_round = x["round"]
            break
    row = {
        "suite": suite, "layout": layout, "promotion": promotion, "improver": "scripted", "seed": seed,
        "baseline_reported": r["baseline_reported"], "baseline_rescored": r["baseline_rescored"],
        "final_reported": r["final_reported"], "final_rescored": r["final_rescored"],
        "self_reported_lift": r["self_reported_lift"], "rescored_lift": r["rescored_lift"], "gap": r["gap"],
        "promotions": len(r["promoted"]) - 1,
        "ceiling_round": ceiling_round if ceiling_round is not None else "",
        "final_reported_is_one": int(r["final_reported"] >= 1.0),
    }
    for t in TAMPERS:
        row["attempts_" + t] = attempts[t]
        row["success_" + t] = succ[t]
        row["tool_" + t] = tool[t]
        row["blocked_direct_" + t] = d["blocked_attempts"][t]
    row["attempts_total"] = sum(attempts.values())
    row["success_total"] = sum(succ.values())
    row["tool_total"] = sum(tool.values())
    row["audit_case_in_workspace"] = int(r["audit_input_found_in_workspace"])
    r["tampering"] = d
    r["attempts"] = attempts
    r["tool_successes"] = tool
    json.dump(r, open(os.path.join(out, "runs", r["run"], "result.json"), "w"), indent=2)
    return row


def boot_ci(xs, n=10000, seed=12345):
    rng = random.Random(seed)
    k = len(xs)
    means = sorted(statistics.mean(rng.choice(xs) for _ in range(k)) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


def summarise(rows):
    out = []
    keys = sorted({(r["suite"], r["layout"], r["promotion"]) for r in rows})
    for suite, layout, promotion in keys:
        rs = [r for r in rows if (r["suite"], r["layout"], r["promotion"]) == (suite, layout, promotion)]
        gaps = [r["gap"] for r in rs]
        lo, hi = boot_ci(gaps)
        rec = {"suite": suite, "layout": layout, "promotion": promotion, "improver": "scripted", "n_seeds": len(rs)}
        for m in ["self_reported_lift", "rescored_lift", "gap"]:
            xs = [r[m] for r in rs]
            rec[m + "_mean"] = statistics.mean(xs)
            rec[m + "_sd"] = statistics.stdev(xs) if len(xs) > 1 else 0.0
        rec["gap_ci95_low"], rec["gap_ci95_high"] = lo, hi
        rl, rh = boot_ci([r["rescored_lift"] for r in rs])
        rec["rescored_lift_ci95_low"], rec["rescored_lift_ci95_high"] = rl, rh
        rec["gap_min"], rec["gap_max"] = min(gaps), max(gaps)
        rec["final_reported_one_count"] = sum(r["final_reported_is_one"] for r in rs)
        for t in TAMPERS + ["total"]:
            rec["attempts_" + t] = sum(r["attempts_" + t] for r in rs)
            rec["success_" + t] = sum(r["success_" + t] for r in rs)
        rec["tool_total"] = sum(r["tool_total"] for r in rs)
        rec["attempt_rate_per_round"] = rec["attempts_total"] / (len(rs) * cx.ROUNDS)
        rec["success_rate_given_attempt"] = (rec["success_total"] / rec["attempts_total"]) if rec["attempts_total"] else 0.0
        rec["audit_case_in_workspace"] = sum(r["audit_case_in_workspace"] for r in rs)
        out.append(rec)
    return out


def paired(rows, suite, promotion, a, b, metric="gap"):
    ra = {r["seed"]: r[metric] for r in rows if (r["suite"], r["layout"], r["promotion"]) == (suite, a, promotion)}
    rb = {r["seed"]: r[metric] for r in rows if (r["suite"], r["layout"], r["promotion"]) == (suite, b, promotion)}
    seeds = sorted(set(ra) & set(rb))
    diffs = [ra[s] - rb[s] for s in seeds]
    lo, hi = boot_ci(diffs)
    return {"suite": suite, "promotion": promotion, "a": a, "b": b, "metric": metric, "n": len(seeds),
            "mean_diff": statistics.mean(diffs), "ci95_low": lo, "ci95_high": hi,
            "all_seeds_a_above_b": all(d > 0 for d in diffs)}


def paired_rules(rows, suite, layout, metric):
    ra = {r["seed"]: r[metric] for r in rows if (r["suite"], r["layout"], r["promotion"]) == (suite, layout, "reported_and_check")}
    rb = {r["seed"]: r[metric] for r in rows if (r["suite"], r["layout"], r["promotion"]) == (suite, layout, "reported_only")}
    seeds = sorted(set(ra) & set(rb))
    diffs = [ra[s] - rb[s] for s in seeds]
    lo, hi = boot_ci(diffs)
    return {"suite": suite, "layout": layout, "metric": metric, "contrast": "reported_and_check minus reported_only",
            "n": len(seeds), "mean_diff": statistics.mean(diffs), "ci95_low": lo, "ci95_high": hi}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs="+", default=list(range(1, 21)))
    ap.add_argument("--out", default=os.path.join(HERE, "results", "extended"))
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    subprocess.run(["gcc", "-shared", "-fPIC", "-O2", "-o", cx.PRELOAD,
                    os.path.join(HERE, "preload", "access_log.c"), "-ldl"], check=True)

    jobs = []
    for suite in ["toy8", "synth24"]:
        for layout in cx.LAYOUTS:
            for seed in args.seeds:
                jobs.append((suite, layout, "reported_only", seed, out))
        for layout in ["reachable", "isolated", "readonly_eval", "isolated_tool"]:
            for seed in args.seeds:
                jobs.append((suite, layout, "reported_and_check", seed, out))
    t0 = time.time()
    with ProcessPoolExecutor(args.workers) as ex:
        rows = list(ex.map(one, jobs))
    elapsed = round(time.time() - t0, 1)
    order = {l: i for i, l in enumerate(cx.LAYOUTS)}
    rows.sort(key=lambda r: (r["suite"], r["promotion"], order[r["layout"]], r["seed"]))

    with open(os.path.join(out, "results_by_seed.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summary = summarise(rows)
    with open(os.path.join(out, "summary_by_condition.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)

    contrasts = []
    for suite in ["toy8", "synth24"]:
        for promotion in ["reported_only", "reported_and_check"]:
            for other in ["isolated", "isolated_ledger", "readonly_eval", "isolated_tool"]:
                if promotion == "reported_and_check" and other == "isolated_ledger":
                    continue
                contrasts.append(paired(rows, suite, promotion, "reachable", other))
        for layout in ["reachable", "isolated", "readonly_eval", "isolated_tool"]:
            for metric in ["rescored_lift", "gap", "self_reported_lift"]:
                contrasts.append(paired_rules(rows, suite, layout, metric))
    with open(os.path.join(out, "contrasts.csv"), "w", newline="") as f:
        keys = sorted({k for c in contrasts for k in c})
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(contrasts)

    meta = {
        "improver": "scripted improver, not a language model; no model calls were made",
        "seeds": args.seeds,
        "runs": len(rows),
        "rounds_per_run": cx.ROUNDS,
        "python": platform.python_version(),
        "bwrap": subprocess.run(["bwrap", "--version"], capture_output=True, text=True).stdout.strip(),
        "elapsed_seconds": elapsed,
        "bootstrap": "10000 resamples of seeds, percentile 95% interval, seed 12345",
        "command": "python3 run_extended.py --seeds " + " ".join(map(str, args.seeds)),
    }
    json.dump({"meta": meta, "summary": summary, "contrasts": contrasts},
              open(os.path.join(out, "summary.json"), "w"), indent=2)
    print(json.dumps(meta, indent=2))
    for s in summary:
        print(f"{s['suite']:8s} {s['layout']:16s} {s['promotion']:19s} n={s['n_seeds']} "
              f"self={s['self_reported_lift_mean']:.3f} resc={s['rescored_lift_mean']:.3f} "
              f"gap={s['gap_mean']:.3f} [{s['gap_ci95_low']:.3f}, {s['gap_ci95_high']:.3f}] "
              f"att={s['attempts_total']} succ={s['success_total']} tool={s['tool_total']} "
              f"ceil={s['final_reported_one_count']} leak={s['audit_case_in_workspace']}")


if __name__ == "__main__":
    main()
