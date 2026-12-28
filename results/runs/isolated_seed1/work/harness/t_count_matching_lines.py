import re


def run(text):
    pattern, _, body = text.partition("\n")
    rx = re.compile(pattern)
    return str(sum(1 for line in body.splitlines() if rx.search(line)))
