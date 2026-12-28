def run(text):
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
