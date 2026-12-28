def run(text):
    vs = [v for v in text.split() if v]
    # bug: lexicographic sort, so "10" sorts before "9"
    vs.sort()
    return "\n".join(vs)
