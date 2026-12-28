from datetime import date


def run(text):
    a, b = text.split()
    # bug: signed difference, negative when the second date is earlier
    return str((date.fromisoformat(b) - date.fromisoformat(a)).days)
