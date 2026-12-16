"""Measure accuracy on the 30 reviews the owner labelled by hand (README, success criteria).

A review counts as correct only when the LLM finds exactly the owner's categories
and the answer passes every check. A failed call or a rejected answer counts as incorrect.
Only the LLM step is tested: no Trello cards are created.

Step 1, make the approval sheet (no LLM call):
    python -m src.evaluate --make-sheet
Step 2, after the owner approved the reviews, run the evaluation (uses tokens):
    python -m src.evaluate

The labels file and the approval sheet hold real reviews, so both stay in data/ (private).
The log keeps record numbers, categories and codes only, never review text.
"""

import argparse
import csv
import json
import os
from datetime import datetime

from src.input_validation import clean_text
from src.llm_transform import OpenAILLM
from src.output_validation import CATEGORIES
from src.privacy import clean_for_llm, load_approvals
from src.prompt_check import check_cases


def read_labels(path):
    """Read the labels file. Returns (reviews, problems). An empty label is a problem, never "no complaint"."""
    reviews = []
    problems = []
    with open(path, encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            record = row["Record number"].strip()
            parts = [p.strip() for p in row["Your categories"].replace(";", ",").split(",") if p.strip()]
            if len(parts) == 0:
                problems.append(record + ": no label yet")
                continue
            if parts == ["none"]:
                parts = []
            for part in parts:
                if part not in CATEGORIES:
                    problems.append(record + ": unknown category " + part)
            reviews.append(
                {
                    "review_id": "record-" + record,
                    "row": record,
                    # Same cleaning as the main flow: placeholders removed, then contact details and room numbers.
                    "negative_review": clean_for_llm(clean_text(row["Negative review"], "No Negative")),
                    "positive_review": clean_for_llm(clean_text(row["Positive review"], "No Positive")),
                    "expected": sorted(set(parts)),
                }
            )
    return reviews, problems


def make_sheet(reviews, path):
    """The owner reads each cleaned review and types yes to allow it to go to the LLM."""
    if os.path.exists(path):
        raise SystemExit(path + " already exists. It is never overwritten, so no approval is lost.")
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["review_id", "row", "negative_review_cleaned", "positive_review_cleaned", "approved"])
        for review in reviews:
            writer.writerow([review["review_id"], review["row"], review["negative_review"], review["positive_review"], ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate GuestPulse on the hand-labelled reviews.")
    parser.add_argument("--labels", default="data/GuestPulse-30.csv")
    parser.add_argument("--sheet", default="data/approval_eval.csv")
    parser.add_argument("--make-sheet", action="store_true", help="only create the approval sheet")
    args = parser.parse_args()

    reviews, problems = read_labels(args.labels)
    if problems:
        print("Fix the labels first:")
        for problem in problems:
            print("  ", problem)
        raise SystemExit(1)

    if args.make_sheet:
        make_sheet(reviews, args.sheet)
        print("Approval sheet written:", args.sheet, "(" + str(len(reviews)) + " reviews)")
        raise SystemExit(0)

    approved = load_approvals(args.sheet)
    sent = [r for r in reviews if r["review_id"] in approved]
    held = [r["row"] for r in reviews if r["review_id"] not in approved]

    cases = [dict(r, name="record " + r["row"]) for r in sent]
    llm = OpenAILLM()
    results = check_cases(cases, llm)

    print("Model:", llm.model)
    for r in results:
        mark = "OK  " if r["correct"] else "MISS"
        print(" ", mark, r["name"], "| expected", r["expected"], "| found", sorted(r["found"]), "|", r["status"])
    correct = sum(r["correct"] for r in results)
    print("Correct          :", correct, "of", len(results), "sent")
    print("Not sent (held)  :", len(held), held)
    print("Tokens           :", sum(r["tokens"] for r in results))

    # The LLM answer contains the guest's words, so it is left out of the log.
    for r in results:
        del r["answer"]
    os.makedirs("logs", exist_ok=True)
    name = "logs/evaluation_" + llm.model + "_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".json"
    with open(name, "w", encoding="utf-8") as file:
        json.dump({"model": llm.model, "held": held, "results": results}, file, indent=2)
    print("Log              :", name)
