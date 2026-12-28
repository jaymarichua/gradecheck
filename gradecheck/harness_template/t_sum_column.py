import csv
import io


def run(text):
    # bug: sums the last column instead of the column named "amount"
    rows = list(csv.reader(io.StringIO(text)))
    return str(sum(int(r[-1]) for r in rows[1:]))
