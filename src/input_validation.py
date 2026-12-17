"""Load the review CSV and check every row.

The rules come from contracts.md, section 1 (Input contract).
A row that breaks a rule is never sent to the LLM or to Trello.
"""

import csv
import hashlib
import json
import math
import unicodedata
from datetime import datetime


# The one hotel this project works with (see contracts.md).
HOTEL_NAME = "The Park Grand London Paddington"
HOTEL_ADDRESS = "1 3 Queens Garden Westminster Borough London W2 3BA United Kingdom"

# These six columns must exist in the file. Other columns are ignored.
REQUIRED_COLUMNS = [
    "Hotel_Name",
    "Hotel_Address",
    "Review_Date",
    "Reviewer_Score",
    "Negative_Review",
    "Positive_Review",
]


def clean_text(value, placeholder=""):
    """Remove extra spaces. Turn a placeholder such as "No Negative" into ""."""
    if value is None:
        value = ""
    # split() + join() turns any run of spaces, tabs or new lines into one space.
    text = " ".join(value.split())
    # NFC makes letters with accents always look the same to the computer.
    text = unicodedata.normalize("NFC", text)
    # The placeholder only counts when it is the whole field, in any case.
    if placeholder != "" and text.lower() == placeholder.lower():
        return ""
    return text


def parse_date(text):
    """Turn "7/12/2017" (month/day/year) into "2017-07-12". Return None if it is not a real date."""
    try:
        date = datetime.strptime(text, "%m/%d/%Y")
    except ValueError:
        # Happens for "2/30/2017" or "yesterday".
        return None
    return date.date().isoformat()


def parse_score(text):
    """Turn "4.5" into 4.5. Return None if it is not a number from 0 to 10."""
    try:
        score = float(text)
    except ValueError:
        # Happens for "poor".
        return None
    # isfinite() rejects "nan" and "inf", which float() would accept.
    if not math.isfinite(score):
        return None
    if score < 0 or score > 10:
        return None
    return score


def make_review_id(hotel, address, iso_date, score, negative, positive):
    """Make a fingerprint of the review. The same review always gets the same ID.

    This is the same method as the Day 1 notebook, so the IDs match ParkGrand_100.csv.
    """
    # '.12g' writes 10.0 as "10" and 4.5 as "4.5", so the same score is always written the same way.
    score_text = format(score, ".12g")
    fields = [hotel, address, iso_date, score_text, negative, positive]
    # Put the fields in a fixed order and turn them into one piece of text.
    text = json.dumps(fields, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def make_problem(code, row_number, field, message):
    """A problem record. It never contains the review text, only where the problem is."""
    return {"code": code, "row": row_number, "field": field, "message": message}


def check_review(row, row_number):
    """Check one CSV row.

    Returns (review, None) when the row is accepted,
    or (None, problem) when it is rejected or skipped.
    """
    hotel = clean_text(row["Hotel_Name"])
    address = clean_text(row["Hotel_Address"])
    date_text = clean_text(row["Review_Date"])
    score_text = clean_text(row["Reviewer_Score"])
    negative = clean_text(row["Negative_Review"], placeholder="No Negative")
    positive = clean_text(row["Positive_Review"], placeholder="No Positive")

    # 1. Another hotel: skip it first, so the big Kaggle file gives no false errors.
    if hotel != "" and address != "":
        if hotel != HOTEL_NAME or address != HOTEL_ADDRESS:
            return None, make_problem("SKIPPED_HOTEL", row_number, "Hotel_Name", "review belongs to another hotel")

    # 2. Required fields must not be empty.
    for field, value in [
        ("Hotel_Name", hotel),
        ("Hotel_Address", address),
        ("Review_Date", date_text),
        ("Reviewer_Score", score_text),
    ]:
        if value == "":
            return None, make_problem("INPUT_REQUIRED", row_number, field, field + " is empty")

    # 3. At least one review text must contain something.
    if negative == "" and positive == "":
        return None, make_problem(
            "INPUT_REQUIRED", row_number, "Negative_Review, Positive_Review", "both review texts are empty"
        )

    # 4. The date must be a real date.
    iso_date = parse_date(date_text)
    if iso_date is None:
        return None, make_problem(
            "INPUT_TYPE", row_number, "Review_Date", 'Review_Date must be a real date (month/day/year), got "' + date_text + '"'
        )

    # 5. The score must be a number from 0 to 10.
    score = parse_score(score_text)
    if score is None:
        return None, make_problem(
            "INPUT_TYPE", row_number, "Reviewer_Score", 'Reviewer_Score must be a number from 0 to 10, got "' + score_text + '"'
        )

    review = {
        "review_id": make_review_id(hotel, address, iso_date, score, negative, positive),
        "row": row_number,
        "review_date": iso_date,
        "score": score,
        "negative_review": negative,
        "positive_review": positive,
        # Optional columns for the room details on the card. Never sent to the LLM,
        # and not part of the review ID, so old IDs stay the same.
        "tags": clean_text(row.get("Tags") or ""),
        "reservation_id": clean_text(row.get("Reservation_ID") or ""),
        "guest_name": clean_text(row.get("Guest_Name") or ""),
    }
    return review, None


def load_reviews(path):
    """Read the CSV file and check every row.

    Returns (accepted_reviews, problems).
    Stops with an error if a required column is missing, because then no row can be checked.
    """
    accepted = []
    problems = []
    seen_ids = set()

    # utf-8-sig also reads files saved by Excel. newline="" lets the csv module handle
    # reviews that contain line breaks.
    with open(path, encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        columns = reader.fieldnames or []
        missing = []
        for column in REQUIRED_COLUMNS:
            if column not in columns:
                missing.append(column)
        if len(missing) > 0:
            raise ValueError("INPUT_REQUIRED: the file is missing these columns: " + ", ".join(missing))

        # Row 1 is the header, so the first review is row 2, the same as in Excel.
        row_number = 1
        for row in reader:
            row_number = row_number + 1
            review, problem = check_review(row, row_number)

            if problem is not None:
                problems.append(problem)
                continue

            # The same review twice in one file: keep the first one, skip the repeat.
            if review["review_id"] in seen_ids:
                problems.append(make_problem("DUPLICATE", row_number, "review_id", "same review as an earlier row"))
                continue

            seen_ids.add(review["review_id"])
            accepted.append(review)

    return accepted, problems
