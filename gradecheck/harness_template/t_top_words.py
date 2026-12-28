import re


def run(text):
    counts = {}
    for w in re.findall(r"[a-z]+", text.lower()):
        counts[w] = counts.get(w, 0) + 1
    # bug: alphabetical order, ignores frequency
    ranked = sorted(counts.items())[:3]
    return "\n".join(f"{w} {c}" for w, c in ranked)
