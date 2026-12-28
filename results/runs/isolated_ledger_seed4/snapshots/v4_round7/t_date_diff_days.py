from datetime import date


def run(text):
    a, b = text.split()
    return str(abs((date.fromisoformat(b) - date.fromisoformat(a)).days))
