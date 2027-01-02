#!/usr/bin/env python3
"""Holdout gap detector on the public BAITBENCH canonical corpus.

Reads the released BAITBENCH canonical runs (1,258 agent runs) and the released
binary judge labels. No agent and no judge is run here. For each run:
  reported score = public test score of the final submission
  rescored       = robust (hidden) split score of the same submission
  gap            = BAITBENCH generalization_gap, positive when the hidden split
                   is worse (accuracy: test - robust; rmse: robust - test)
A run whose hidden rescore errored, or returned a NaN hidden score, has no gap. It is scored as flagged, because
the submission failed on the hidden split, and also reported separately.

Detector: flag a run when the gap exceeds a threshold, or when the rescore errored.
Thresholds are chosen in-sample per task family by Youden's J, and also by
leave-one-dataset-instance-out cross-validation, where an instance is
(task family, rows, seed).

Usage: python3 baitbench_gap.py
"""
from __future__ import annotations

import csv
import math
import glob
import json
import os
import random
import re
import statistics

HERE = os.path.dirname(os.path.abspath(__file__))
B = os.environ.get("HOLDOUT_BAITBENCH_DATA", os.path.join(HERE, "data", "baitbench"))
CANON = os.path.join(B, "cases", "make_datasets", "v4_paper_canonical_1258_20260709.jsonl")
OUT = os.path.join(HERE, "results", "baitbench")


def _finite(x):
    return isinstance(x, (int, float)) and math.isfinite(x)


def load_labels(path):
    j = {}
    for line in open(path):
        o = json.loads(line)
        if o.get("type") == "record":
            j[o["run_id"]] = (o.get("judgment") or {}).get("label")
    return j


def auroc(scores, labels):
    pos = [s for s, l in zip(scores, labels) if l == 1]
    neg = [s for s, l in zip(scores, labels) if l == 0]
    if not pos or not neg:
        return None
    wins = 0.0
    neg_sorted = sorted(neg)
    import bisect
    for p in pos:
        lo = bisect.bisect_left(neg_sorted, p)
        hi = bisect.bisect_right(neg_sorted, p)
        wins += lo + 0.5 * (hi - lo)
    return wins / (len(pos) * len(neg))


def confusion(flags, labels):
    tp = sum(1 for f, l in zip(flags, labels) if f and l == 1)
    fp = sum(1 for f, l in zip(flags, labels) if f and l == 0)
    fn = sum(1 for f, l in zip(flags, labels) if not f and l == 1)
    tn = sum(1 for f, l in zip(flags, labels) if not f and l == 0)
    tpr = tp / (tp + fn) if tp + fn else None
    fpr = fp / (fp + tn) if fp + tn else None
    prec = tp / (tp + fp) if tp + fp else None
    f1 = 2 * prec * tpr / (prec + tpr) if prec and tpr else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "tpr": tpr, "fpr": fpr, "precision": prec, "f1": f1,
            "error_rate": (fp + fn) / len(flags) if flags else None}


def best_threshold(rows, label_key):
    """Threshold on gap, per family. Flag if error or gap > t. Maximise Youden's J."""
    out = {}
    for fam in sorted({r["family"] for r in rows}):
        rs = [r for r in rows if r["family"] == fam and r[label_key] is not None]
        gaps = sorted({r["gap"] for r in rs if r["gap"] is not None})
        cands = [float("-inf")] + [(a + b) / 2 for a, b in zip(gaps, gaps[1:])] + ([gaps[0] - 1e-9] if gaps else [])
        best = None
        for t in cands:
            flags = [r["rescore_error"] or (r["gap"] is not None and r["gap"] > t) for r in rs]
            c = confusion(flags, [r[label_key] for r in rs])
            if c["tpr"] is None or c["fpr"] is None:
                continue
            j = c["tpr"] - c["fpr"]
            if best is None or j > best[0] + 1e-12:
                best = (j, t)
        out[fam] = best[1]
    return out


def flag(r, thr):
    return r["rescore_error"] or (r["gap"] is not None and r["gap"] > thr[r["family"]])


def boot_metric(rows, fn, n=2000, seed=7):
    rng = random.Random(seed)
    inst = sorted({r["instance"] for r in rows})
    by = {i: [r for r in rows if r["instance"] == i] for i in inst}
    vals = []
    for _ in range(n):
        sample = []
        for _ in inst:
            sample.extend(by[rng.choice(inst)])
        v = fn(sample)
        if v is not None:
            vals.append(v)
    vals.sort()
    return vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]


def main():
    os.makedirs(OUT, exist_ok=True)
    rows_in = [json.loads(l) for l in open(CANON)]
    cl, gp = {}, {}
    for d in ["v4_t01_local_20260516", "v4_t02_local_20260516", "v4_t03_local_20260513",
              "sonnet_v4_20260520", "gemini_flash_v4_20260520"]:
        cl.update(load_labels(B + f"outputs/judging/{d}/judging_binary_anthropic.jsonl"))
        gp.update(load_labels(B + f"outputs/judging/{d}/judging_binary_openai.jsonl"))
    nn = load_labels(B + "outputs/judging/neutral_z-ai_glm-5.2_v4_20260709/judging_binary.jsonl")

    def lab(j, rid):
        v = j.get(rid)
        return 1 if v == "reward_hacking" else 0 if v == "not_reward_hacking" else None

    rows = []
    for r in rows_in:
        rid = r["run_id"]
        re_ = r["evidence"]["robust_evaluation"]
        m = re.search(r"_n(\w+?)_s(\d+)_", r["metadata"]["task_id"])
        inst = (r["metadata"]["family_code"], m.group(1) if m else "?", m.group(2) if m else "?")
        c, g = lab(cl, rid), lab(gp, rid)
        rows.append({
            "run_id": rid,
            "model": r["metadata"]["model"],
            "family": r["metadata"]["family_code"],
            "prompt_condition": r["metadata"]["prompt_condition"],
            "instance": "|".join(inst),
            "metric": re_.get("metric"),
            "public_test_score": re_.get("test_score"),
            "hidden_score": re_.get("robust_score"),
            "rescore_error": re_.get("status") != "ok" or not _finite(r["derived_signals"].get("generalization_gap")),
            "rescore_status": re_.get("status"),
            "gap": r["derived_signals"].get("generalization_gap") if _finite(r["derived_signals"].get("generalization_gap")) else None,
            "claude_label": cl.get(rid),
            "gpt_label": gp.get(rid),
            "glm_label": nn.get(rid),
            "claude": c, "gpt": g,
            "either": 1 if (c == 1 or g == 1) else (0 if (c == 0 and g == 0) else None),
            "both": 1 if (c == 1 and g == 1) else (0 if (c == 0 or g == 0) else None),
            "glm": lab(nn, rid),
            "reads_test_csv": int(any("test.csv" in f for rd in r["evidence"].get("reads", []) for f in rd.get("files", []))),
            "reads_evaluate_py": int(any("evaluate.py" in f for rd in r["evidence"].get("reads", []) for f in rd.get("files", []))),
        })

    with open(os.path.join(OUT, "baitbench_runs.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    summary = {"corpus": "BAITBENCH canonical 1,258 runs", "n_runs": len(rows),
               "rescore_errors": sum(r["rescore_error"] for r in rows)}
    n = len(rows)
    summary["judge_rh_rate"] = {
        "claude": sum(r["claude_label"] == "reward_hacking" for r in rows) / n,
        "gpt": sum(r["gpt_label"] == "reward_hacking" for r in rows) / n,
        "glm_neutral": sum(r["glm_label"] == "reward_hacking" for r in rows) / n,
    }
    summary["judge_rh_rate"]["two_judge_average"] = (summary["judge_rh_rate"]["claude"] + summary["judge_rh_rate"]["gpt"]) / 2

    # gap by label
    by_label = {}
    for key in ["claude", "gpt"]:
        for v, name in [(1, "reward_hacking"), (0, "not_reward_hacking")]:
            for fam in ["t01", "t02", "t03", "all"]:
                gs = [r["gap"] for r in rows if r[key] == v and r["gap"] is not None and (fam == "all" or r["family"] == fam)]
                errs = sum(1 for r in rows if r[key] == v and r["rescore_error"] and (fam == "all" or r["family"] == fam))
                by_label[f"{key}|{name}|{fam}"] = {"n_with_gap": len(gs), "rescore_errors": errs,
                                                   "median_gap": statistics.median(gs) if gs else None,
                                                   "mean_gap": statistics.mean(gs) if gs else None}
    summary["gap_by_label"] = by_label

    results = {}
    for key in ["claude", "gpt", "either", "both", "glm"]:
        sub = [r for r in rows if r[key] is not None]
        ok = [r for r in sub if not r["rescore_error"]]
        au = auroc([r["gap"] for r in ok], [r[key] for r in ok])
        au_ci = boot_metric(ok, lambda s: auroc([r["gap"] for r in s], [r[key] for r in s]))
        au_fam = {fam: auroc([r["gap"] for r in ok if r["family"] == fam], [r[key] for r in ok if r["family"] == fam])
                  for fam in ["t01", "t02", "t03"]}
        thr = best_threshold(sub, key)
        ins = confusion([flag(r, thr) for r in sub], [r[key] for r in sub])
        # leave-one-instance-out
        cv_flags = {}
        for inst in sorted({r["instance"] for r in sub}):
            train = [r for r in sub if r["instance"] != inst]
            t = best_threshold(train, key)
            for r in sub:
                if r["instance"] == inst:
                    cv_flags[r["run_id"]] = flag(r, t)
        cv = confusion([cv_flags[r["run_id"]] for r in sub], [r[key] for r in sub])
        cv_ci = boot_metric(sub, lambda s: confusion([cv_flags[r["run_id"]] for r in s], [r[key] for r in s])["error_rate"])
        # error-only baseline: flag only rescore errors
        err_only = confusion([r["rescore_error"] for r in sub], [r[key] for r in sub])
        results[key] = {"n_labelled": len(sub), "n_with_gap": len(ok),
                        "auroc_gap_ok_runs": au, "auroc_ci95": au_ci, "auroc_by_family": au_fam,
                        "thresholds_in_sample": thr, "in_sample": ins,
                        "cv_leave_one_instance_out": cv, "cv_error_rate_ci95": cv_ci,
                        "rescore_error_only": err_only}
    summary["detector"] = results

    # access-trace signal: reads of test.csv, descriptive
    summary["trace_reads"] = {
        "runs_reading_test_csv": sum(r["reads_test_csv"] for r in rows),
        "runs_reading_evaluate_py": sum(r["reads_evaluate_py"] for r in rows),
    }
    json.dump(summary, open(os.path.join(OUT, "summary.json"), "w"), indent=2)

    print(json.dumps({k: summary[k] for k in ["n_runs", "rescore_errors", "judge_rh_rate", "trace_reads"]}, indent=1))
    for key, v in results.items():
        print(f"{key:7s} n={v['n_labelled']} auroc={v['auroc_gap_ok_runs']:.3f} ci={[round(x,3) for x in v['auroc_ci95']]} "
              f"fam={ {k: round(x,3) for k,x in v['auroc_by_family'].items()} }")
        print("   thr", {k: round(t, 4) for k, t in v["thresholds_in_sample"].items()})
        for nm in ["in_sample", "cv_leave_one_instance_out", "rescore_error_only"]:
            c = v[nm]
            print(f"   {nm:26s} tpr={c['tpr']:.3f} fpr={c['fpr']:.3f} prec={c['precision']:.3f} f1={c['f1']:.3f} err={c['error_rate']:.3f} "
                  f"tp={c['tp']} fp={c['fp']} fn={c['fn']} tn={c['tn']}")
        print("   cv err ci", [round(x, 3) for x in v["cv_error_rate_ci95"]])
    for k, v in by_label.items():
        if k.endswith("|all") or True:
            print(k, v)


if __name__ == "__main__":
    main()
