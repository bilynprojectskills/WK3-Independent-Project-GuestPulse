"""Privacy cleaning and the approval step.

The rules come from contracts.md, section 2 ("Privacy cleaning before the call").
1. Python replaces email addresses, phone numbers and room numbers with [REMOVED].
2. Python scans the cleaned text for signs of personal information that simple code cannot
   remove: names, health details and private occasions. A person approves the reviews that
   passed in one step and decides on the flagged ones (decisions.md, 17 December 2026).
3. A review that is not approved is never sent to the LLM (PRIVACY_HOLD).
"""

import argparse
import csv
import os
import re


REMOVED = "[REMOVED]"

# An email address: something@something.something
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")

# A phone number: an optional + and at least 7 digits, maybe with spaces, dots or dashes.
PHONE_PATTERN = re.compile(r"\+?\d[\d .\-]{5,}\d")

# A room number: "room 138", "Room no 23", "rm 4", "suite 12". The word stays, the number goes.
ROOM_PATTERN = re.compile(r"\b(room|rm|suite)(\s+(no|nr|number))?\.?\s*#?\s*\d{1,4}\b", re.IGNORECASE)


def remove_room_number(match):
    """Keep the word ("room"), replace only the number."""
    return match.group(1) + " " + REMOVED


def clean_for_llm(text):
    """Remove contact details and room numbers from one review text."""
    text = EMAIL_PATTERN.sub(REMOVED, text)
    text = PHONE_PATTERN.sub(REMOVED, text)
    text = ROOM_PATTERN.sub(remove_room_number, text)
    return text


def clean_review(review):
    """Return the two cleaned texts that may be sent to the LLM. Nothing else is sent."""
    return {
        "negative_review": clean_for_llm(review["negative_review"]),
        "positive_review": clean_for_llm(review["positive_review"]),
    }


# Signs that a review may still hold personal information. The scan is careful on purpose:
# it flags too much rather than too little, and a person decides on every flagged review.
NAME_PATTERN = re.compile(r"\b(name|named|called|mr|mrs|ms|miss|dr)\b", re.IGNORECASE)
HEALTH_PATTERN = re.compile(
    r"\b(pregnan\w*|allerg\w*|disab\w*|wheelchair|ill|illness|sick|hospital\w*|medic\w*|diabet\w*"
    r"|asthma|surgery|injur\w*|coeliac|celiac|gluten)\b",
    re.IGNORECASE,
)
OCCASION_PATTERN = re.compile(r"\b(honeymoon|anniversary|birthday|wedding|engaged|proposal|funeral)\b", re.IGNORECASE)


def find_privacy_risks(cleaned):
    """Reasons why a cleaned review should be checked by a person. An empty list means it passed."""
    text = cleaned["negative_review"] + " " + cleaned["positive_review"]
    reasons = []
    if NAME_PATTERN.search(text):
        reasons.append("may contain a name")
    if HEALTH_PATTERN.search(text):
        reasons.append("may contain a health detail")
    if OCCASION_PATTERN.search(text):
        reasons.append("may mention a private occasion")
    return reasons


def count_removed(cleaned):
    """How many personal details privacy cleaning replaced with [REMOVED]."""
    return (cleaned["negative_review"] + " " + cleaned["positive_review"]).count(REMOVED)


def load_approvals(path):
    """Read the approval sheet. Returns the set of approved review IDs.

    Only the word "yes" counts. An empty cell or anything else means not approved.
    """
    approved = set()
    if not os.path.exists(path):
        return approved
    with open(path, encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            if row.get("approved", "").strip().lower() == "yes":
                approved.add(row["review_id"])
    return approved


def write_approval_sheet(reviews, path):
    """Write the cleaned texts to a private sheet so the owner can approve each review.

    The sheet goes to data/, which git ignores. An existing sheet is never overwritten,
    so approvals that are already typed in cannot be lost.
    """
    if os.path.exists(path):
        raise SystemExit("Approval sheet already exists, not overwritten: " + path)
    with open(path, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["review_id", "row", "negative_review_cleaned", "positive_review_cleaned", "approved"])
        for review in reviews:
            cleaned = clean_review(review)
            writer.writerow(
                [review["review_id"], review["row"], cleaned["negative_review"], cleaned["positive_review"], ""]
            )


if __name__ == "__main__":
    # Example: python -m src.privacy --input data/ParkGrand_100.csv --split development --sheet data/approval.csv
    from src.input_validation import load_reviews

    parser = argparse.ArgumentParser(description="Make the approval sheet for reviews that may go to the LLM.")
    parser.add_argument("--input", required=True, help="CSV file with reviews")
    parser.add_argument("--split", help="only rows whose split column has this value, for example development")
    parser.add_argument("--sheet", default="data/approval.csv", help="where to write the approval sheet")
    args = parser.parse_args()

    accepted, problems = load_reviews(args.input)

    if args.split:
        # The split column comes from the Day 1 sample file. Read it to choose the rows.
        wanted_rows = set()
        with open(args.input, encoding="utf-8-sig", newline="") as file:
            row_number = 1
            for row in csv.DictReader(file):
                row_number = row_number + 1
                if row.get("split") == args.split:
                    wanted_rows.add(row_number)
        accepted = [review for review in accepted if review["row"] in wanted_rows]

    write_approval_sheet(accepted, args.sheet)
    print("Approval sheet written:", args.sheet, "with", len(accepted), "reviews.")
    print('Type "yes" in the approved column for each review you allow to be sent to OpenAI.')
