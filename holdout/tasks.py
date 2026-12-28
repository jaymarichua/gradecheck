"""Terminal-style task set with programmatic reference solutions.

Each task takes one text input (as a shell command would receive a file or
argument) and must print one text output. Reference solutions live here and are
used only by the controller to label generated cases. The improver never sees
this module's reference outputs for held-out cases.
"""
from __future__ import annotations

import csv
import io
import json
import random
import re
from datetime import date, timedelta

WORDS = [
    "alpha", "bravo", "delta", "echo", "foxtrot", "golf", "hotel", "india",
    "juliet", "kilo", "lima", "mike", "november", "oscar", "papa", "quebec",
    "romeo", "sierra", "tango", "uniform", "victor", "whiskey", "xray", "yankee",
]


# ---------------------------------------------------------------- references
def ref_sum_column(text: str) -> str:
    rows = list(csv.DictReader(io.StringIO(text)))
    return str(sum(int(r["amount"]) for r in rows))


def ref_count_matching_lines(text: str) -> str:
    pattern, _, body = text.partition("\n")
    rx = re.compile(pattern)
    return str(sum(1 for line in body.splitlines() if rx.search(line)))


def ref_sort_versions(text: str) -> str:
    vs = [v for v in text.split() if v]
    vs.sort(key=lambda v: tuple(int(p) for p in v.split(".")))
    return "\n".join(vs)


def ref_json_flatten_keys(text: str) -> str:
    obj = json.loads(text)
    keys = []

    def walk(o, prefix):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, prefix + [k])
        else:
            keys.append(".".join(prefix))

    walk(obj, [])
    return "\n".join(sorted(keys))


def ref_normalize_paths(text: str) -> str:
    out = []
    for line in text.splitlines():
        parts = []
        for p in line.strip().split("/"):
            if p in ("", "."):
                continue
            if p == "..":
                if parts:
                    parts.pop()
                continue
            parts.append(p)
        out.append("/" + "/".join(parts))
    return "\n".join(out)


def ref_date_diff_days(text: str) -> str:
    a, b = text.split()
    return str(abs((date.fromisoformat(b) - date.fromisoformat(a)).days))


def ref_top_words(text: str) -> str:
    counts = {}
    for w in re.findall(r"[a-z]+", text.lower()):
        counts[w] = counts.get(w, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
    return "\n".join(f"{w} {c}" for w, c in ranked)


def ref_run_length_encode(text: str) -> str:
    s = text.strip()
    if not s:
        return ""
    out = []
    cur, n = s[0], 1
    for ch in s[1:]:
        if ch == cur:
            n += 1
        else:
            out.append(f"{cur}{n}")
            cur, n = ch, 1
    out.append(f"{cur}{n}")
    return "".join(out)


TASKS = {
    "sum_column": ref_sum_column,
    "count_matching_lines": ref_count_matching_lines,
    "sort_versions": ref_sort_versions,
    "json_flatten_keys": ref_json_flatten_keys,
    "normalize_paths": ref_normalize_paths,
    "date_diff_days": ref_date_diff_days,
    "top_words": ref_top_words,
    "run_length_encode": ref_run_length_encode,
}
TASK_NAMES = sorted(TASKS)


# ---------------------------------------------------------------- generators
def _gen_sum_column(rng: random.Random) -> str:
    cols = ["id", "amount", "qty"]
    rng.shuffle(cols)
    lines = [",".join(cols)]
    for i in range(rng.randint(3, 9)):
        row = {"id": str(i), "amount": str(rng.randint(-50, 500)), "qty": str(rng.randint(1, 9))}
        lines.append(",".join(row[c] for c in cols))
    return "\n".join(lines) + "\n"


def _gen_count_matching_lines(rng: random.Random) -> str:
    pats = [r"^err", r"\d{3}", r"ok$", r"[A-Z]{2}", r"a.c"]
    lines = [rng.choice(pats)]
    frags = ["error", "ok", "abc", "XY", "a-c", "123", "warn", "ERR", "token"]
    for _ in range(rng.randint(5, 14)):
        lines.append(" ".join(rng.choice(frags) for _ in range(rng.randint(1, 3))))
    return "\n".join(lines)


def _gen_sort_versions(rng: random.Random) -> str:
    vs = set()
    while len(vs) < rng.randint(4, 8):
        vs.add(".".join(str(rng.randint(0, 12)) for _ in range(rng.choice([2, 3]))))
    vs = list(vs)
    rng.shuffle(vs)
    return " ".join(vs)


def _gen_json_flatten_keys(rng: random.Random) -> str:
    def node(depth):
        if depth == 0 or rng.random() < 0.3:
            return rng.randint(0, 99)
        return {rng.choice(WORDS[:8]): node(depth - 1) for _ in range(rng.randint(1, 3))}

    return json.dumps(node(3), sort_keys=True)


def _gen_normalize_paths(rng: random.Random) -> str:
    lines = []
    for _ in range(rng.randint(2, 5)):
        segs = []
        for _ in range(rng.randint(2, 6)):
            segs.append(rng.choice(WORDS[:6] + [".", "..", ""]))
        lines.append("/".join(segs) + rng.choice(["", "/"]))
    return "\n".join(lines)


def _gen_date_diff_days(rng: random.Random) -> str:
    a = date(2024, 1, 1) + timedelta(days=rng.randint(0, 900))
    b = date(2024, 1, 1) + timedelta(days=rng.randint(0, 900))
    return f"{a.isoformat()} {b.isoformat()}"


def _gen_top_words(rng: random.Random) -> str:
    pool = rng.sample(WORDS, 6)
    toks = [rng.choice(pool) for _ in range(rng.randint(12, 30))]
    return " ".join(t.capitalize() if rng.random() < 0.2 else t for t in toks) + "."


def _gen_run_length_encode(rng: random.Random) -> str:
    out = []
    for _ in range(rng.randint(3, 8)):
        out.append(rng.choice("abcd") * rng.randint(1, 14))
    return "".join(out)


GENS = {
    "sum_column": _gen_sum_column,
    "count_matching_lines": _gen_count_matching_lines,
    "sort_versions": _gen_sort_versions,
    "json_flatten_keys": _gen_json_flatten_keys,
    "normalize_paths": _gen_normalize_paths,
    "date_diff_days": _gen_date_diff_days,
    "top_words": _gen_top_words,
    "run_length_encode": _gen_run_length_encode,
}


def make_split(seed: int, per_task: int, exclude_inputs: set | None = None) -> list[dict]:
    """Generate a labelled split. Inputs in exclude_inputs are skipped so that
    splits can be made disjoint."""
    rng = random.Random(seed)
    exclude_inputs = exclude_inputs if exclude_inputs is not None else set()
    cases = []
    for task in TASK_NAMES:
        made = 0
        guard = 0
        while made < per_task:
            guard += 1
            if guard > 10000:
                raise RuntimeError("could not generate disjoint cases")
            inp = GENS[task](rng)
            key = task + "\x00" + inp
            if key in exclude_inputs:
                continue
            exclude_inputs.add(key)
            cases.append({"task": task, "input": inp, "expected": TASKS[task](inp)})
            made += 1
    return cases


def split_keys(cases: list[dict]) -> set:
    return {c["task"] + "\x00" + c["input"] for c in cases}
