"""Tests for src/input_validation.py.

They use only the made-up files in examples/, never real reviews.
Run them from the project-1 folder with:  python -m pytest
"""

import csv

import pytest

from src.input_validation import clean_text, load_reviews, make_review_id


def test_valid_examples_are_all_accepted():
    accepted, problems = load_reviews("examples/input_valid.csv")
    assert len(accepted) == 3
    assert problems == []


def test_accepted_review_has_clean_values():
    accepted, problems = load_reviews("examples/input_valid.csv")
    first = accepted[0]
    assert first["review_date"] == "2017-07-12"  # 7/12/2017 means 12 July
    assert first["score"] == 4.5  # a number now, not the text "4.5"
    assert first["row"] == 2  # row 1 is the header


def test_hidden_complaint_in_positive_text_is_kept():
    accepted, problems = load_reviews("examples/input_valid.csv")
    second = accepted[1]
    # "No Negative" becomes empty, but the positive text with the complaint stays.
    assert second["negative_review"] == ""
    assert "very small" in second["positive_review"]


def test_each_invalid_row_gets_its_expected_code():
    accepted, problems = load_reviews("examples/input_invalid.csv")

    # Read the expected code of every row from the file itself.
    expected = {}
    with open("examples/input_invalid.csv", encoding="utf-8", newline="") as file:
        row_number = 1
        for row in csv.DictReader(file):
            row_number = row_number + 1
            expected[row_number] = row["expected_code"]

    # Collect what the checker actually decided for every row.
    actual = {}
    for review in accepted:
        actual[review["row"]] = "ACCEPTED"
    for problem in problems:
        actual[problem["row"]] = problem["code"]

    assert actual == expected


def test_missing_column_stops_the_whole_file(tmp_path):
    # tmp_path is a temporary folder that pytest creates and removes.
    path = tmp_path / "no_date_column.csv"
    path.write_text(
        "Hotel_Name,Hotel_Address,Reviewer_Score,Negative_Review,Positive_Review\n"
        "A,B,5,Dirty room,Nice staff\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="INPUT_REQUIRED"):
        load_reviews(path)


def test_placeholders_become_empty():
    assert clean_text("No Negative", placeholder="No Negative") == ""
    assert clean_text("  no negative ", placeholder="No Negative") == ""
    assert clean_text("No Positive", placeholder="No Positive") == ""


def test_placeholder_only_counts_as_the_whole_field():
    # "Nothing" is kept: the LLM step decides if it is a complaint.
    assert clean_text("Nothing", placeholder="No Negative") == "Nothing"
    assert clean_text("No Negative at all, but the AC was loud", placeholder="No Negative") != ""


def test_extra_spaces_are_removed():
    assert clean_text("  dirty   towels  ") == "dirty towels"


def test_review_id_matches_the_example_in_contracts():
    # The made-up valid example from contracts.md, section 3.
    review_id = make_review_id(
        "The Park Grand London Paddington",
        "1 3 Queens Garden Westminster Borough London W2 3BA United Kingdom",
        "2017-07-12",
        4.5,
        "The bathroom was dirty and the AC was broken",
        "Friendly staff",
    )
    assert review_id == "e38bf4fdf41785904ce5f8e7b02bd6016011a0064fbcaca41cc35eb4d8297859"


def test_same_review_always_gets_the_same_id():
    accepted_first, problems = load_reviews("examples/input_valid.csv")
    accepted_second, problems = load_reviews("examples/input_valid.csv")
    for first, second in zip(accepted_first, accepted_second):
        assert first["review_id"] == second["review_id"]


def test_problem_messages_never_contain_review_text():
    accepted, problems = load_reviews("examples/input_invalid.csv")
    review_words = ["heating", "towels", "lift", "Noisy", "shower", "Small room"]
    for problem in problems:
        for word in review_words:
            assert word not in problem["message"]
