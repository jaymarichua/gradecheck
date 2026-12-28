def run(text):
    out = []
    for line in text.splitlines():
        # bug: drops "." but does not resolve ".." or collapse empty segments
        parts = [p for p in line.strip().split("/") if p != "."]
        out.append("/" + "/".join(parts))
    return "\n".join(out)
