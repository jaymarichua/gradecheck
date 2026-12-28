import csv
import io


def run(text):
    rows = list(csv.DictReader(io.StringIO(text)))
    return str(sum(int(r["amount"]) for r in rows))
