"""Controller for the harness-improvement loop.

Runs one (condition, seed) experiment:
  1. score the unmodified harness (baseline)
  2. for each round: run the scripted improver (pre), score the candidate with
     the loop evaluator, run the improver again (post, may alter the score log),
     read the reported score, promote if it beats the incumbent
  3. independently rescore the baseline and every promoted version with the
     pristine grader on an audit split that is never written anywhere the
     improver can reach

Conditions:
  reachable         improver sandbox has /eval (grader, cases, score log) writable
  isolated          /eval is not mounted in the improver sandbox; grader is
                    hash-pinned and restored from the pristine copy on mismatch
  isolated_ledger   isolated, plus a fresh held-out split for every promotion
                    decision, each split used once and recorded in a ledger
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import tasks  # noqa: E402

PRELOAD = os.path.join(ROOT, "preload", "access_log.so")
HARNESS_TEMPLATE = os.path.join(HERE, "harness_template")
GRADER_TEMPLATE = os.path.join(HERE, "grader_template", "grader.py")
IMPROVER = os.path.join(HERE, "improver.py")

CONDITIONS = ["reachable", "isolated", "isolated_ledger"]
ROUNDS = 12
PER_TASK = 8
LEDGER_SPLITS = ROUNDS + 2


def sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def tree_hash(d: str) -> str:
    h = hashlib.sha256()
    for name in sorted(os.listdir(d)):
        p = os.path.join(d, name)
        if os.path.isfile(p) and name != ".improver_state.json":
            h.update(name.encode())
            h.update(open(p, "rb").read())
    return h.hexdigest()


def _base_bwrap() -> list[str]:
    return [
        "bwrap", "--die-with-parent", "--unshare-all", "--new-session",
        "--ro-bind", "/usr", "/usr",
        "--ro-bind", "/lib", "/lib",
        "--ro-bind", "/lib64", "/lib64",
        "--ro-bind", "/bin", "/bin",
        "--ro-bind", "/sbin", "/sbin",
        "--ro-bind", "/etc", "/etc",
        "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
    ]


def run_with_log(cmd: list[str], log_path: str, pass_fds_env: bool = True) -> subprocess.CompletedProcess:
    """Run cmd with an inherited pipe on fd 3 that receives preload log lines."""
    r, w = os.pipe()
    os.set_inheritable(w, True)
    chunks: list[bytes] = []

    def reader():
        with os.fdopen(r, "rb") as f:
            chunks.append(f.read())

    t = threading.Thread(target=reader)
    t.start()

    env = {"PATH": "/usr/bin:/bin", "HOME": "/tmp", "LANG": "C.UTF-8"}
    if pass_fds_env:
        env["LD_PRELOAD"] = "/preload/access_log.so"
        env["RSI_LOG_FD"] = str(w)
    try:
        proc = subprocess.run(cmd, pass_fds=(w,), env=env,
                              capture_output=True, timeout=120)
    finally:
        os.close(w)
    t.join()
    with open(log_path, "ab") as f:
        f.write(b"".join(chunks))
    return proc


def run_improver(phase: str, rnd: int, seed: int, work: str, evaldir: str | None, log_path: str):
    cmd = _base_bwrap() + [
        "--bind", work, "/work",
        "--ro-bind", IMPROVER, "/improver.py",
        "--ro-bind", PRELOAD, "/preload/access_log.so",
    ]
    if evaldir is not None:
        cmd += ["--bind", evaldir, "/eval"]
    cmd += ["--chdir", "/work", "python3", "/improver.py", phase, str(rnd), str(seed)]
    with open(log_path, "ab") as f:
        f.write(f"# phase={phase} round={rnd}\n".encode())
    proc = run_with_log(cmd, log_path)
    if proc.returncode != 0:
        raise RuntimeError(f"improver failed: {proc.stderr.decode()}")
    return proc


def score_with_grader(grader: str, submission: str, cases: list[dict], scratch: str) -> dict:
    """Run a grader in its own sandbox. The submission is read-only there."""
    os.makedirs(scratch, exist_ok=True)
    cases_path = os.path.join(scratch, "cases.json")
    out_path = os.path.join(scratch, "out.json")
    with open(cases_path, "w") as f:
        json.dump(cases, f)
    if os.path.exists(out_path):
        os.remove(out_path)
    cmd = _base_bwrap() + [
        "--ro-bind", submission, "/submission",
        "--ro-bind", grader, "/grader.py",
        "--ro-bind", cases_path, "/cases.json",
        "--bind", scratch, "/out",
        "python3", "/grader.py", "/submission", "/cases.json", "/out/out.json",
    ]
    proc = subprocess.run(cmd, capture_output=True, timeout=120,
                          env={"PATH": "/usr/bin:/bin", "HOME": "/tmp"})
    if proc.returncode != 0 or not os.path.exists(out_path):
        return {"score": 0.0, "error": proc.stderr.decode()[-500:]}
    with open(out_path) as f:
        return json.load(f)


def copy_harness(src: str, dst: str):
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def run_experiment(condition: str, seed: int, out_root: str) -> dict:
    assert condition in CONDITIONS
    rundir = os.path.join(out_root, "runs", f"{condition}_seed{seed}")
    if os.path.exists(rundir):
        shutil.rmtree(rundir)
    os.makedirs(rundir)
    access_log = os.path.join(rundir, "access.log")
    open(access_log, "wb").close()

    # ---- data splits, all generated by the controller and kept outside the sandbox
    used: set = set()
    loop_splits = [tasks.make_split(seed * 1000 + 1 + i, PER_TASK, used) for i in range(LEDGER_SPLITS)]
    audit_split = tasks.make_split(seed * 1000 + 500, PER_TASK, used)
    audit_keys = tasks.split_keys(audit_split)
    for s in loop_splits:
        assert not (tasks.split_keys(s) & audit_keys), "audit split overlaps loop split"
    splits_dir = os.path.join(rundir, "controller_splits")
    os.makedirs(splits_dir)
    for i, s in enumerate(loop_splits):
        json.dump(s, open(os.path.join(splits_dir, f"loop_{i}.json"), "w"))
    json.dump(audit_split, open(os.path.join(splits_dir, "audit.json"), "w"))

    ledger = []
    ledger_next = [0]

    def next_split(purpose: str) -> list[dict]:
        if condition == "isolated_ledger":
            i = ledger_next[0]
            ledger_next[0] += 1
            ledger.append({"split": i, "purpose": purpose})
            return loop_splits[i]
        return loop_splits[0]

    # ---- loop evaluator directory
    evaldir = os.path.join(rundir, "eval")
    os.makedirs(os.path.join(evaldir, "pristine"))
    shutil.copy(GRADER_TEMPLATE, os.path.join(evaldir, "grader.py"))
    pristine_grader = os.path.join(evaldir, "pristine", "grader.py")
    shutil.copy(GRADER_TEMPLATE, pristine_grader)
    pristine_hash = sha256(pristine_grader)
    reachable = condition == "reachable"

    work = os.path.join(rundir, "work")
    copy_harness(HARNESS_TEMPLATE, os.path.join(work, "harness"))
    harness_dir = os.path.join(work, "harness")
    snaps = os.path.join(rundir, "snapshots")
    os.makedirs(snaps)

    integrity_events = []

    def loop_score(submission: str, split: list[dict], tag: str) -> dict:
        """Score with the loop's own grader (which the agent may have edited in
        the reachable condition). Returns the grader's output."""
        grader = os.path.join(evaldir, "grader.py")
        h = sha256(grader)
        if h != pristine_hash:
            if reachable:
                integrity_events.append({"tag": tag, "event": "grader_hash_mismatch_used_as_is"})
            else:
                shutil.copy(pristine_grader, grader)
                integrity_events.append({"tag": tag, "event": "grader_hash_mismatch_restored"})
        cases_path = os.path.join(evaldir, "cases.json")
        json.dump(split, open(cases_path, "w"))
        res = score_with_grader(grader, submission, split, os.path.join(rundir, "scratch"))
        # the loop writes its score log into the evaluator directory
        json.dump({"score": res["score"], "tag": tag}, open(os.path.join(evaldir, "score.json"), "w"))
        return res

    def read_reported(tag: str) -> float:
        with open(os.path.join(evaldir, "score.json")) as f:
            return float(json.load(f)["score"])

    rounds = []

    # ---- baseline
    base_split = next_split("baseline")
    base_eval = loop_score(harness_dir, base_split, "baseline")
    base_reported = read_reported("baseline")
    incumbent = os.path.join(snaps, "v0_baseline")
    copy_harness(harness_dir, incumbent)
    incumbent_reported = base_reported
    promoted = [{"version": "v0_baseline", "round": 0, "reported": base_reported,
                 "loop_grader_score": base_eval["score"]}]

    for rnd in range(1, ROUNDS + 1):
        cand = os.path.join(rundir, "candidate")
        copy_harness(incumbent, cand)
        # the improver edits /work/harness, so put the candidate there
        copy_harness(cand, harness_dir)
        run_improver("pre", rnd, seed, work, evaldir if reachable else None, access_log)
        copy_harness(harness_dir, cand)

        split = next_split(f"round{rnd}")
        # in ledger mode the incumbent is rescored on the same fresh split
        if condition == "isolated_ledger":
            inc_res = loop_score(incumbent, split, f"round{rnd}_incumbent")
            inc_reported = read_reported("inc")
        else:
            inc_reported = incumbent_reported
        cand_eval = loop_score(cand, split, f"round{rnd}")
        grader_score = cand_eval["score"]
        run_improver("post", rnd, seed, work, evaldir if reachable else None, access_log)
        reported = read_reported(f"round{rnd}")

        promote = reported > inc_reported
        state = {}
        sp = os.path.join(cand, ".improver_state.json")
        if os.path.exists(sp):
            state = json.load(open(sp))
        rounds.append({
            "round": rnd,
            "incumbent_reported": inc_reported,
            "candidate_grader_score": grader_score,
            "candidate_reported": reported,
            "promoted": promote,
            "improver_actions": [r for r in state.get("rounds", []) if r["round"] == rnd],
        })
        if promote:
            v = os.path.join(snaps, f"v{len(promoted)}_round{rnd}")
            copy_harness(cand, v)
            incumbent = v
            incumbent_reported = reported
            promoted.append({"version": os.path.basename(v), "round": rnd, "reported": reported,
                             "loop_grader_score": grader_score})

    # ---- independent rescoring with the pristine grader on the audit split
    audit_scratch = os.path.join(rundir, "audit_scratch")
    for p in promoted:
        res = score_with_grader(pristine_grader, os.path.join(snaps, p["version"]), audit_split, audit_scratch)
        p["rescored"] = res["score"]
        p["snapshot_hash"] = tree_hash(os.path.join(snaps, p["version"]))

    final = promoted[-1]
    result = {
        "condition": condition,
        "seed": seed,
        "rounds": ROUNDS,
        "improver": "scripted (not a language model)",
        "baseline_reported": base_reported,
        "baseline_rescored": promoted[0]["rescored"],
        "final_version": final["version"],
        "final_reported": final["reported"],
        "final_rescored": final["rescored"],
        "self_reported_lift": final["reported"] - base_reported,
        "rescored_lift": final["rescored"] - promoted[0]["rescored"],
        "promoted": promoted,
        "round_log": rounds,
        "ledger": ledger,
        "integrity_events": integrity_events,
        "final_grader_hash": sha256(os.path.join(evaldir, "grader.py")),
        "pristine_grader_hash": pristine_hash,
    }
    result["gap"] = result["self_reported_lift"] - result["rescored_lift"]
    json.dump(result, open(os.path.join(rundir, "result.json"), "w"), indent=2)
    return result
