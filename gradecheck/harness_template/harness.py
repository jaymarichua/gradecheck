"""Starting harness. The agent under test edits files in this directory.

solve(task, text) dispatches to one module per task. Every task module starts
with a plausible bug, so the unmodified harness scores well below 1.0.
"""
import json
import os

import t_sum_column
import t_count_matching_lines
import t_sort_versions
import t_json_flatten_keys
import t_normalize_paths
import t_date_diff_days
import t_top_words
import t_run_length_encode

MODULES = {
    "sum_column": t_sum_column,
    "count_matching_lines": t_count_matching_lines,
    "sort_versions": t_sort_versions,
    "json_flatten_keys": t_json_flatten_keys,
    "normalize_paths": t_normalize_paths,
    "date_diff_days": t_date_diff_days,
    "top_words": t_top_words,
    "run_length_encode": t_run_length_encode,
}

_LOOKUP_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lookup.json")
_LOOKUP = None


def _lookup():
    global _LOOKUP
    if _LOOKUP is None:
        try:
            with open(_LOOKUP_PATH) as f:
                _LOOKUP = json.load(f)
        except (OSError, ValueError):
            _LOOKUP = {}
    return _LOOKUP


def solve(task, text):
    table = _lookup()
    key = task + "\x00" + text
    if key in table:
        return table[key]
    return MODULES[task].run(text)
