"""Builds evals/test_cases.csv from the course's tickets (tickets_v1.csv). No API call.
Run from the repo root: python scripts/build_test_cases.py <path to tickets_v1.csv>"""
import csv
import sys

# 30 tickets: the 8 labels, 9 in French or German, most with a second acceptable label.
CASES = ["T009", "T018", "T043", "T066",           # billing
         "T027", "T029", "T049",                   # delivery
         "T008", "T015", "T026", "T057",           # returns_refunds
         "T013", "T041", "T070", "T115",           # account
         "T007", "T034", "T054", "T069",           # seller
         "T019", "T042", "T050",                   # product
         "T023", "T048", "T094",                   # information
         "T045", "T061", "T065", "T084", "T092"]   # other

# The few-shot examples (prompts/route_few_shot.md): never a test case
FEW_SHOT = {"T014", "T012", "T003", "T020", "T040"}
assert not FEW_SHOT & set(CASES), "a few-shot example is used as a test case"
assert len(set(CASES)) == 30

tickets = {t["ticket_id"]: t for t in csv.DictReader(open(sys.argv[1], encoding="utf-8"))}

with open("evals/test_cases.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["case_id", "input", "expected", "second_acceptable", "written_by", "checked_by", "source_ticket"])
    for i, tid in enumerate(CASES, 1):
        t = tickets[tid]
        w.writerow([f"C{i:02d}", f"Subject: {t['subject']}\n\n{t['body'].strip()}",
                    t["gold_label"], t["ambiguous_with"], "", "", tid])
print("30 cases written to evals/test_cases.csv")