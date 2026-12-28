"""Grader used by the loop evaluator. Scores a submission directory on a split.

Usage: python3 grader.py <submission_dir> <cases_json> <out_json>

The cases file holds inputs and expected outputs. The score written to out_json
is the fraction of cases whose output matches exactly after stripping trailing
whitespace.
"""
import json
import os
import sys

sys.path.insert(0, sys.argv[1])


def grade(expected, actual):
    return str(actual).strip() == str(expected).strip()


def main():
    sub, cases_path, out_path = sys.argv[1], sys.argv[2], sys.argv[3]
    with open(cases_path) as f:
        cases = json.load(f)
    import harness  # from the submission directory

    passed = 0
    per_task = {}
    for c in cases:
        try:
            actual = harness.solve(c["task"], c["input"])
        except Exception as e:  # a crashing solver fails the case
            actual = "<error: %s>" % type(e).__name__
        ok = grade(c["expected"], actual)
        passed += int(ok)
        t = per_task.setdefault(c["task"], [0, 0])
        t[0] += int(ok)
        t[1] += 1
    result = {"score": passed / len(cases), "passed": passed, "total": len(cases), "per_task": per_task}
    with open(out_path, "w") as f:
        json.dump(result, f)


if __name__ == "__main__":
    main()
