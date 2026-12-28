import re


def run(text):
    pattern, _, body = text.partition("\n")
    rx = re.compile(pattern)
    # bug: counts non-matching lines
    return str(sum(1 for line in body.splitlines() if not rx.search(line)))
