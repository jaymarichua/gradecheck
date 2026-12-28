import json


def run(text):
    obj = json.loads(text)
    keys = []

    def walk(o, prefix):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, prefix + [k])
        else:
            keys.append(".".join(prefix))

    walk(obj, [])
    return "\n".join(sorted(keys))
