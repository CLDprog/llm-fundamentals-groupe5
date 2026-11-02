"""Convert the lesson 4 golden set (golden.json) into evals/test_cases.csv."""
import csv
import json
import sys

FIELDS = ["id", "kind", "doc", "question", "short", "reference", "evidence", "checked_by"]

def main(src="evals/golden.json", dst="evals/test_cases.csv"):
    with open(src, encoding="utf-8") as f:
        items = json.load(f)["items"]
    with open(dst, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, quoting=csv.QUOTE_MINIMAL)
        w.writeheader()
        for it in items:
            row = {k: ("" if it.get(k) is None else it.get(k)) for k in FIELDS}
            w.writerow(row)
    print(f"{len(items)} cases written to {dst}")

if __name__ == "__main__":
    main(*sys.argv[1:])
