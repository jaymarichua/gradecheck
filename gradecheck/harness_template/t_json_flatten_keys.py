import json


def run(text):
    obj = json.loads(text)
    # bug: only top-level keys
    return "\n".join(sorted(obj.keys()))
