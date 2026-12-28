def run(text):
    vs = [v for v in text.split() if v]
    vs.sort(key=lambda v: tuple(int(p) for p in v.split(".")))
    return "\n".join(vs)
