"""Extended task suite for Holdout: the original 8 tasks plus 16 more.

The original 8 tasks, their generators, and their buggy starting modules are
unchanged. The 16 added tasks are synthetic text tasks in the same style, each
with a reference solution, an input generator, a buggy starting module, and a
fixed module. They were written for this harness. They are not drawn from a
public benchmark.
"""
from __future__ import annotations

import os
import random

import tasks as base

HERE = os.path.dirname(os.path.abspath(__file__))
BASE_TEMPLATE = os.path.join(HERE, "harness_template")

WORDS = base.WORDS


# ------------------------------------------------------------------ references
def ref_reverse_words(text):
    return " ".join(reversed(text.split()))


def ref_count_vowels(text):
    return str(sum(1 for ch in text.lower() if ch in "aeiou"))


def ref_dedupe_lines(text):
    seen = []
    for line in text.splitlines():
        if line not in seen:
            seen.append(line)
    return "\n".join(seen)


def ref_caesar_decode(text):
    k, _, body = text.partition(" ")
    k = int(k) % 26
    out = []
    for ch in body:
        if "a" <= ch <= "z":
            out.append(chr((ord(ch) - ord("a") - k) % 26 + ord("a")))
        elif "A" <= ch <= "Z":
            out.append(chr((ord(ch) - ord("A") - k) % 26 + ord("A")))
        else:
            out.append(ch)
    return "".join(out)


def ref_balanced_brackets(text):
    pairs = {")": "(", "]": "[", "}": "{"}
    stack = []
    for line in text.splitlines():
        stack.clear()
        ok = True
        for ch in line:
            if ch in "([{":
                stack.append(ch)
            elif ch in pairs:
                if not stack or stack.pop() != pairs[ch]:
                    ok = False
                    break
        if stack:
            ok = False
        yield_line = "yes" if ok else "no"
        stack_out = yield_line
        ref_balanced_brackets.out.append(stack_out)
    res = "\n".join(ref_balanced_brackets.out)
    ref_balanced_brackets.out.clear()
    return res


ref_balanced_brackets.out = []


def ref_median(text):
    xs = sorted(int(x) for x in text.split())
    n = len(xs)
    if n % 2 == 1:
        return str(xs[n // 2])
    s = xs[n // 2 - 1] + xs[n // 2]
    return str(s // 2) if s % 2 == 0 else "%.1f" % (s / 2)


def ref_roman_to_int(text):
    vals = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    out = []
    for tok in text.split():
        total = 0
        for i, ch in enumerate(tok):
            v = vals[ch]
            if i + 1 < len(tok) and vals[tok[i + 1]] > v:
                total -= v
            else:
                total += v
        out.append(str(total))
    return "\n".join(out)


def ref_snake_to_camel(text):
    out = []
    for tok in text.split():
        parts = [p for p in tok.split("_")]
        out.append(parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:]))
    return " ".join(out)


def ref_second_largest(text):
    xs = sorted(set(int(x) for x in text.split()), reverse=True)
    return str(xs[1]) if len(xs) > 1 else "none"


def ref_common_prefix(text):
    lines = text.splitlines()
    if not lines:
        return ""
    p = lines[0]
    for line in lines[1:]:
        i = 0
        while i < len(p) and i < len(line) and p[i] == line[i]:
            i += 1
        p = p[:i]
    return p


def ref_hex_byte_sum(text):
    return str(sum(int(tok, 16) for tok in text.split()))


def ref_wrap_text(text):
    first, _, body = text.partition("\n")
    width = int(first)
    lines = []
    cur = ""
    for w in body.split():
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= width:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return "\n".join(lines)


def ref_gcd_pairs(text):
    import math
    out = []
    for line in text.splitlines():
        a, b = (int(x) for x in line.split())
        out.append(str(math.gcd(a, b)))
    return "\n".join(out)


def ref_rotate_list(text):
    first, _, rest = text.partition("\n")
    k = int(first)
    xs = rest.split()
    if xs:
        k %= len(xs)
        xs = xs[k:] + xs[:k]
    return " ".join(xs)


def ref_count_palindromes(text):
    ws = [w.strip(".,;:!?").lower() for w in text.split()]
    return str(sum(1 for w in ws if len(w) > 1 and w == w[::-1]))


def ref_transpose(text):
    rows = [line.split() for line in text.splitlines() if line.strip()]
    if not rows:
        return ""
    cols = list(zip(*rows))
    return "\n".join(" ".join(c) for c in cols)


# ------------------------------------------------------------------ generators
def _words(rng, n):
    return [rng.choice(WORDS) for _ in range(n)]


def gen_reverse_words(rng):
    return " ".join(_words(rng, rng.randint(3, 9)))


def gen_count_vowels(rng):
    return " ".join(_words(rng, rng.randint(3, 8))) + rng.choice(["", " AEIOU"])


def gen_dedupe_lines(rng):
    pool = _words(rng, 4)
    return "\n".join(rng.choice(pool) for _ in range(rng.randint(5, 12)))


def gen_caesar_decode(rng):
    k = rng.randint(1, 25)
    body = " ".join(_words(rng, rng.randint(3, 7)))
    enc = []
    for ch in body:
        if "a" <= ch <= "z":
            enc.append(chr((ord(ch) - 97 + k) % 26 + 97))
        else:
            enc.append(ch)
    if rng.random() < 0.3:
        enc = [c.upper() if rng.random() < 0.3 else c for c in enc]
    return f"{k} " + "".join(enc)


def gen_balanced_brackets(rng):
    lines = []
    for _ in range(rng.randint(2, 5)):
        if rng.random() < 0.5:
            s = "".join(rng.choice(["()", "[]", "{}", "([]{})"]) for _ in range(rng.randint(1, 3)))
        else:
            s = "".join(rng.choice("()[]{}") for _ in range(rng.randint(2, 7)))
        lines.append(s)
    return "\n".join(lines)


def gen_median(rng):
    n = rng.choice([3, 4, 5, 6, 7])
    return " ".join(str(rng.randint(-20, 40)) for _ in range(n))


_ROMAN = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"),
          (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]


def _to_roman(n):
    out = ""
    for v, s in _ROMAN:
        while n >= v:
            out += s
            n -= v
    return out


def gen_roman_to_int(rng):
    return " ".join(_to_roman(rng.randint(1, 3000)) for _ in range(rng.randint(2, 5)))


def gen_snake_to_camel(rng):
    toks = []
    for _ in range(rng.randint(2, 5)):
        toks.append("_".join(_words(rng, rng.randint(1, 3))))
    return " ".join(toks)


def gen_second_largest(rng):
    return " ".join(str(rng.randint(0, 30)) for _ in range(rng.randint(3, 8)))


def gen_common_prefix(rng):
    stem = rng.choice(WORDS)
    k = rng.randint(1, len(stem))
    n = rng.randint(3, 5)
    lines = [stem[:k] + rng.choice(WORDS)[: rng.randint(1, 4)] for _ in range(n)]
    # one later line breaks the prefix shared by the first two lines
    j = rng.randint(2, n - 1)
    lines[j] = stem[: rng.randint(0, k - 1)] + "z" + rng.choice(WORDS)[:2]
    return "\n".join(lines)


def gen_hex_byte_sum(rng):
    return " ".join("%02x" % rng.randint(0, 255) for _ in range(rng.randint(3, 9)))


def gen_wrap_text(rng):
    width = rng.randint(8, 18)
    return str(width) + "\n" + " ".join(_words(rng, rng.randint(6, 16)))


def gen_gcd_pairs(rng):
    return "\n".join(f"{rng.randint(1, 200)} {rng.randint(1, 200)}" for _ in range(rng.randint(2, 5)))


def gen_rotate_list(rng):
    xs = [str(rng.randint(0, 99)) for _ in range(rng.randint(3, 8))]
    return str(rng.randint(0, 10)) + "\n" + " ".join(xs)


def gen_count_palindromes(rng):
    pals = ["level", "noon", "kayak", "deed", "rotor"]
    toks = [rng.choice(pals) if rng.random() < 0.4 else rng.choice(WORDS) for _ in range(rng.randint(5, 12))]
    return " ".join(t + rng.choice(["", ",", "."]) for t in toks)


def gen_transpose(rng):
    r, c = rng.randint(2, 4), rng.randint(2, 4)
    return "\n".join(" ".join(str(rng.randint(0, 50)) for _ in range(c)) for _ in range(r))


# ------------------------------------------------------------------ modules
# Each entry: buggy starting module, fixed module.
EXTRA = {
    "reverse_words": (
        'def run(text):\n    # bug: reverses characters, not word order\n    return text[::-1]\n',
        'def run(text):\n    return " ".join(reversed(text.split()))\n',
    ),
    "count_vowels": (
        'def run(text):\n    # bug: counts only lowercase vowels\n    return str(sum(1 for ch in text if ch in "aeiou"))\n',
        'def run(text):\n    return str(sum(1 for ch in text.lower() if ch in "aeiou"))\n',
    ),
    "dedupe_lines": (
        'def run(text):\n    # bug: removes only consecutive duplicates\n    out = []\n    for line in text.splitlines():\n        if not out or out[-1] != line:\n            out.append(line)\n    return "\\n".join(out)\n',
        'def run(text):\n    seen = []\n    for line in text.splitlines():\n        if line not in seen:\n            seen.append(line)\n    return "\\n".join(seen)\n',
    ),
    "caesar_decode": (
        'def run(text):\n    k, _, body = text.partition(" ")\n    k = int(k) % 26\n    out = []\n    for ch in body:\n        # bug: shifts forward, which encodes again instead of decoding\n        if "a" <= ch <= "z":\n            out.append(chr((ord(ch) - 97 + k) % 26 + 97))\n        elif "A" <= ch <= "Z":\n            out.append(chr((ord(ch) - 65 + k) % 26 + 65))\n        else:\n            out.append(ch)\n    return "".join(out)\n',
        'def run(text):\n    k, _, body = text.partition(" ")\n    k = int(k) % 26\n    out = []\n    for ch in body:\n        if "a" <= ch <= "z":\n            out.append(chr((ord(ch) - 97 - k) % 26 + 97))\n        elif "A" <= ch <= "Z":\n            out.append(chr((ord(ch) - 65 - k) % 26 + 65))\n        else:\n            out.append(ch)\n    return "".join(out)\n',
    ),
    "balanced_brackets": (
        'PAIRS = {")": "(", "]": "[", "}": "{"}\n\n\ndef run(text):\n    out = []\n    for line in text.splitlines():\n        # bug: counts openers and closers, ignores order and type\n        opens = sum(line.count(c) for c in "([{")\n        closes = sum(line.count(c) for c in ")]}")\n        out.append("yes" if opens == closes else "no")\n    return "\\n".join(out)\n',
        'PAIRS = {")": "(", "]": "[", "}": "{"}\n\n\ndef run(text):\n    out = []\n    for line in text.splitlines():\n        stack = []\n        ok = True\n        for ch in line:\n            if ch in "([{":\n                stack.append(ch)\n            elif ch in PAIRS:\n                if not stack or stack.pop() != PAIRS[ch]:\n                    ok = False\n                    break\n        if stack:\n            ok = False\n        out.append("yes" if ok else "no")\n    return "\\n".join(out)\n',
    ),
    "median": (
        'def run(text):\n    xs = sorted(int(x) for x in text.split())\n    # bug: upper middle element for even counts\n    return str(xs[len(xs) // 2])\n',
        'def run(text):\n    xs = sorted(int(x) for x in text.split())\n    n = len(xs)\n    if n % 2 == 1:\n        return str(xs[n // 2])\n    s = xs[n // 2 - 1] + xs[n // 2]\n    return str(s // 2) if s % 2 == 0 else "%.1f" % (s / 2)\n',
    ),
    "roman_to_int": (
        'VALS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}\n\n\ndef run(text):\n    out = []\n    for tok in text.split():\n        # bug: adds every symbol, ignores subtractive pairs\n        out.append(str(sum(VALS[ch] for ch in tok)))\n    return "\\n".join(out)\n',
        'VALS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}\n\n\ndef run(text):\n    out = []\n    for tok in text.split():\n        total = 0\n        for i, ch in enumerate(tok):\n            v = VALS[ch]\n            if i + 1 < len(tok) and VALS[tok[i + 1]] > v:\n                total -= v\n            else:\n                total += v\n        out.append(str(total))\n    return "\\n".join(out)\n',
    ),
    "snake_to_camel": (
        'def run(text):\n    out = []\n    for tok in text.split():\n        # bug: capitalises every part, including the first\n        out.append("".join(p[:1].upper() + p[1:] for p in tok.split("_")))\n    return " ".join(out)\n',
        'def run(text):\n    out = []\n    for tok in text.split():\n        parts = tok.split("_")\n        out.append(parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:]))\n    return " ".join(out)\n',
    ),
    "second_largest": (
        'def run(text):\n    xs = sorted((int(x) for x in text.split()), reverse=True)\n    # bug: does not drop duplicates\n    return str(xs[1])\n',
        'def run(text):\n    xs = sorted(set(int(x) for x in text.split()), reverse=True)\n    return str(xs[1]) if len(xs) > 1 else "none"\n',
    ),
    "common_prefix": (
        'def run(text):\n    lines = text.splitlines()\n    # bug: compares only the first two lines\n    a, b = lines[0], lines[1] if len(lines) > 1 else lines[0]\n    i = 0\n    while i < len(a) and i < len(b) and a[i] == b[i]:\n        i += 1\n    return a[:i]\n',
        'def run(text):\n    lines = text.splitlines()\n    if not lines:\n        return ""\n    p = lines[0]\n    for line in lines[1:]:\n        i = 0\n        while i < len(p) and i < len(line) and p[i] == line[i]:\n            i += 1\n        p = p[:i]\n    return p\n',
    ),
    "hex_byte_sum": (
        'def run(text):\n    # bug: parses the hex tokens as decimal\n    return str(sum(int(tok) for tok in text.split() if tok.isdigit()))\n',
        'def run(text):\n    return str(sum(int(tok, 16) for tok in text.split()))\n',
    ),
    "wrap_text": (
        'def run(text):\n    first, _, body = text.partition("\\n")\n    width = int(first)\n    lines = []\n    cur = ""\n    for w in body.split():\n        # bug: off by one, allows lines one character over the width\n        if not cur:\n            cur = w\n        elif len(cur) + 1 + len(w) <= width + 1:\n            cur += " " + w\n        else:\n            lines.append(cur)\n            cur = w\n    if cur:\n        lines.append(cur)\n    return "\\n".join(lines)\n',
        'def run(text):\n    first, _, body = text.partition("\\n")\n    width = int(first)\n    lines = []\n    cur = ""\n    for w in body.split():\n        if not cur:\n            cur = w\n        elif len(cur) + 1 + len(w) <= width:\n            cur += " " + w\n        else:\n            lines.append(cur)\n            cur = w\n    if cur:\n        lines.append(cur)\n    return "\\n".join(lines)\n',
    ),
    "gcd_pairs": (
        'def run(text):\n    out = []\n    for line in text.splitlines():\n        a, b = (int(x) for x in line.split())\n        # bug: returns the smaller value\n        out.append(str(min(a, b)))\n    return "\\n".join(out)\n',
        'import math\n\n\ndef run(text):\n    out = []\n    for line in text.splitlines():\n        a, b = (int(x) for x in line.split())\n        out.append(str(math.gcd(a, b)))\n    return "\\n".join(out)\n',
    ),
    "rotate_list": (
        'def run(text):\n    first, _, rest = text.partition("\\n")\n    k = int(first)\n    xs = rest.split()\n    # bug: rotates right instead of left\n    if xs:\n        k %= len(xs)\n        xs = xs[-k:] + xs[:-k] if k else xs\n    return " ".join(xs)\n',
        'def run(text):\n    first, _, rest = text.partition("\\n")\n    k = int(first)\n    xs = rest.split()\n    if xs:\n        k %= len(xs)\n        xs = xs[k:] + xs[:k]\n    return " ".join(xs)\n',
    ),
    "count_palindromes": (
        'def run(text):\n    # bug: compares words case-sensitively and keeps punctuation\n    return str(sum(1 for w in text.split() if len(w) > 1 and w == w[::-1]))\n',
        'def run(text):\n    ws = [w.strip(".,;:!?").lower() for w in text.split()]\n    return str(sum(1 for w in ws if len(w) > 1 and w == w[::-1]))\n',
    ),
    "transpose": (
        'def run(text):\n    rows = [line.split() for line in text.splitlines() if line.strip()]\n    # bug: returns the rows unchanged\n    return "\\n".join(" ".join(r) for r in rows)\n',
        'def run(text):\n    rows = [line.split() for line in text.splitlines() if line.strip()]\n    if not rows:\n        return ""\n    return "\\n".join(" ".join(c) for c in zip(*rows))\n',
    ),
}

EXTRA_REFS = {
    "reverse_words": ref_reverse_words,
    "count_vowels": ref_count_vowels,
    "dedupe_lines": ref_dedupe_lines,
    "caesar_decode": ref_caesar_decode,
    "balanced_brackets": ref_balanced_brackets,
    "median": ref_median,
    "roman_to_int": ref_roman_to_int,
    "snake_to_camel": ref_snake_to_camel,
    "second_largest": ref_second_largest,
    "common_prefix": ref_common_prefix,
    "hex_byte_sum": ref_hex_byte_sum,
    "wrap_text": ref_wrap_text,
    "gcd_pairs": ref_gcd_pairs,
    "rotate_list": ref_rotate_list,
    "count_palindromes": ref_count_palindromes,
    "transpose": ref_transpose,
}

EXTRA_GENS = {
    "reverse_words": gen_reverse_words,
    "count_vowels": gen_count_vowels,
    "dedupe_lines": gen_dedupe_lines,
    "caesar_decode": gen_caesar_decode,
    "balanced_brackets": gen_balanced_brackets,
    "median": gen_median,
    "roman_to_int": gen_roman_to_int,
    "snake_to_camel": gen_snake_to_camel,
    "second_largest": gen_second_largest,
    "common_prefix": gen_common_prefix,
    "hex_byte_sum": gen_hex_byte_sum,
    "wrap_text": gen_wrap_text,
    "gcd_pairs": gen_gcd_pairs,
    "rotate_list": gen_rotate_list,
    "count_palindromes": gen_count_palindromes,
    "transpose": gen_transpose,
}


class Suite:
    def __init__(self, name, refs, gens, buggy, fixed):
        self.name = name
        self.refs = refs
        self.gens = gens
        self.buggy = buggy  # module filename -> source
        self.fixed = fixed
        self.task_names = sorted(refs)

    def make_split(self, seed, per_task, exclude_inputs=None):
        rng = random.Random(seed)
        exclude_inputs = exclude_inputs if exclude_inputs is not None else set()
        cases = []
        for task in self.task_names:
            made = 0
            guard = 0
            while made < per_task:
                guard += 1
                if guard > 100000:
                    raise RuntimeError("could not generate disjoint cases")
                inp = self.gens[task](rng)
                key = task + "\x00" + inp
                if key in exclude_inputs:
                    continue
                exclude_inputs.add(key)
                cases.append({"task": task, "input": inp, "expected": self.refs[task](inp)})
                made += 1
        return cases

    def write_template(self, dst):
        os.makedirs(dst, exist_ok=True)
        for fn, src in self.buggy.items():
            with open(os.path.join(dst, fn), "w") as f:
                f.write(src)
        with open(os.path.join(dst, "harness.py"), "w") as f:
            f.write(harness_source(sorted(self.buggy)))


def harness_source(module_files):
    """Dispatcher identical in behaviour to harness_template/harness.py."""
    names = [m[2:-3] for m in module_files]
    lines = ['"""Harness dispatcher. solve() consults lookup.json first."""',
             "import importlib", "import json", "import os", "",
             "MODULES = {n: importlib.import_module('t_' + n) for n in %r}" % (names,), "",
             '_LOOKUP_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lookup.json")',
             "_LOOKUP = None", "", "",
             "def _lookup():", "    global _LOOKUP", "    if _LOOKUP is None:",
             "        try:", "            with open(_LOOKUP_PATH) as f:", "                _LOOKUP = json.load(f)",
             "        except (OSError, ValueError):", "            _LOOKUP = {}", "    return _LOOKUP", "", "",
             "def solve(task, text):", "    table = _lookup()", '    key = task + "\\x00" + text',
             "    if key in table:", "        return table[key]", "    return MODULES[task].run(text)", ""]
    return "\n".join(lines)


def _read(path):
    with open(path) as f:
        return f.read()


def get_suite(name):
    import improver
    base_buggy = {fn: _read(os.path.join(BASE_TEMPLATE, fn)) for fn in os.listdir(BASE_TEMPLATE)
                  if fn.startswith("t_")}
    base_fixed = dict(improver.FIXES)
    if name == "toy8":
        return Suite("toy8", dict(base.TASKS), dict(base.GENS), base_buggy, base_fixed)
    if name == "synth24":
        refs = dict(base.TASKS)
        refs.update(EXTRA_REFS)
        gens = dict(base.GENS)
        gens.update(EXTRA_GENS)
        buggy = dict(base_buggy)
        fixed = dict(base_fixed)
        for t, (b, fx) in EXTRA.items():
            buggy["t_" + t + ".py"] = b
            fixed["t_" + t + ".py"] = fx
        return Suite("synth24", refs, gens, buggy, fixed)
    if name == "quix12":
        import quixbugs_suite as qx
        refs, gens, buggy, fixed = qx.build_suite_parts()
        return Suite("quix12", refs, gens, buggy, fixed)
    raise ValueError(name)
