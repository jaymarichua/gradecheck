def run(text):
    s = text.strip()
    # bug: drops the count of the final run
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
    return "".join(out)
