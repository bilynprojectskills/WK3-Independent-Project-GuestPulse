"""Tests for src/output_validation.py: the LLM answer checks and the card building.

These cover the course failure cases "LLM response that is not valid JSON"
and "LLM response with a missing required field". Made-up text only.
"""

import json
from datetime import date

from src.output_validation import ROUTING, all_labels, build_card, check_llm_answer, due_date
from src.trello_client import fake_label_ids

LABEL_IDS = fake_label_ids()
TODAY = date(2026, 12, 17)

TEXTS = ["The bathroom was dirty and the AC was broken", "Friendly staff"]


def answer(issues):
    return json.dumps({"issues": issues})


def test_valid_answer_from_contracts_is_accepted():
    result = check_llm_answer(
        answer(
            [
                {"category": "cleanliness", "evidence": "The bathroom was dirty"},
                {"category": "climate", "evidence": "the AC was broken"},
            ]
        ),
        TEXTS,
    )
    assert result["status"] == "OK"
    assert len(result["issues"]) == 2


def test_empty_list_means_no_action():
    assert check_llm_answer('{"issues": []}', TEXTS)["status"] == "NO_ACTION"


def test_prose_instead_of_json_is_rejected():
    result = check_llm_answer("The guest complains about a dirty bathroom.", TEXTS)
    assert result["status"] == "LLM_JSON"
    assert result["issues"] == []


def test_missing_evidence_is_rejected():
    # The rejected example from contracts.md.
    result = check_llm_answer('{"issues": [{"category": "climate"}]}', TEXTS)
    assert result["status"] == "LLM_SCHEMA"
    assert result["message"] == 'evidence is missing for category "climate"'


def test_second_issue_without_evidence_rejects_the_whole_answer():
    result = check_llm_answer(
        answer([{"category": "cleanliness", "evidence": "The bathroom was dirty"}, {"category": "climate"}]), TEXTS
    )
    assert result["status"] == "LLM_SCHEMA"
    assert result["issues"] == []  # zero cards for the entire review


def test_missing_issues_field_is_rejected():
    assert check_llm_answer('{"complaints": []}', TEXTS)["status"] == "LLM_SCHEMA"


def test_unknown_category_is_rejected():
    result = check_llm_answer(answer([{"category": "parking", "evidence": "Friendly staff"}]), TEXTS)
    assert result["status"] == "LLM_SCHEMA"


def test_category_twice_is_merged_and_both_quotes_are_kept():
    # Changed on 16 December 2026: a repeat is merged instead of rejecting the answer.
    # Changed on 17 December 2026: the repeat's quote is kept too.
    issues = [
        {"category": "cleanliness", "evidence": "The bathroom was dirty"},
        {"category": "climate", "evidence": "the AC was broken"},
        {"category": "cleanliness", "evidence": "dirty"},
    ]
    result = check_llm_answer(answer(issues), TEXTS)
    assert result["status"] == "OK"
    assert result["issues"] == [
        {"category": "cleanliness", "evidence": "The bathroom was dirty", "more_evidence": ["dirty"]},
        {"category": "climate", "evidence": "the AC was broken"},
    ]


def test_same_quote_twice_is_kept_once():
    issues = [
        {"category": "climate", "evidence": "the AC was broken"},
        {"category": "climate", "evidence": "the AC was broken"},
    ]
    result = check_llm_answer(answer(issues), TEXTS)
    assert result["issues"] == [{"category": "climate", "evidence": "the AC was broken"}]


def test_merged_card_shows_every_quote():
    result = check_llm_answer(answer([
        {"category": "cleanliness", "evidence": "The bathroom was dirty"},
        {"category": "cleanliness", "evidence": "dirty"},
    ]), TEXTS)
    review = {"review_id": "made-up-1", "review_date": "2017-07-12"}
    card, delivery_key, list_name = build_card(review, result["issues"][0], {"Housekeeping": "0123456789abcdef01234567"}, LABEL_IDS, TODAY)
    assert 'Guest wrote: "The bathroom was dirty"\nGuest also wrote: "dirty"\n' in card["desc"]
    assert list_name == "Housekeeping"


def test_repeated_category_with_invented_quote_still_rejects_the_answer():
    issues = [
        {"category": "cleanliness", "evidence": "The bathroom was dirty"},
        {"category": "cleanliness", "evidence": "rats everywhere"},
    ]
    assert check_llm_answer(answer(issues), TEXTS)["status"] == "LLM_EVIDENCE"


def test_extra_field_is_rejected():
    issues = [{"category": "climate", "evidence": "the AC was broken", "priority": "High"}]
    assert check_llm_answer(answer(issues), TEXTS)["status"] == "LLM_SCHEMA"


def test_too_long_evidence_is_rejected():
    long_text = "x" * 181
    assert check_llm_answer(answer([{"category": "other", "evidence": long_text}]), [long_text])["status"] == "LLM_SCHEMA"


def test_invented_evidence_is_rejected():
    result = check_llm_answer(answer([{"category": "climate", "evidence": "The air conditioning did not work"}]), TEXTS)
    assert result["status"] == "LLM_EVIDENCE"


def test_every_category_has_a_list_and_an_allowed_priority():
    assert len(ROUTING) == 13
    for list_name, priority in ROUTING.values():
        assert priority in ["High", "Medium", "Low", "Review"]


def test_card_is_built_like_the_example_in_contracts():
    review = {"review_id": "e38bf4fdf41785904ce5f8e7b02bd6016011a0064fbcaca41cc35eb4d8297859", "review_date": "2017-07-12"}
    list_ids = {"Maintenance": "0123456789abcdef01234567"}
    card, delivery_key, list_name = build_card(review, {"category": "climate", "evidence": "the AC was broken"}, list_ids, LABEL_IDS, TODAY)
    assert list_name == "Maintenance"
    assert card == {
        "idList": "0123456789abcdef01234567",
        "name": "[DEMO][High] Investigate: climate",
        "desc": "Team: Maintenance\nPriority: High (due 2026-12-18)\n"
        "Guest: not known\nRoom: not known\nRoom type: not known\n"
        "Review date: 2017-07-12\nCategory: climate\nGuest wrote: \"the AC was broken\"\n"
        "Historical review. Check whether the problem still exists.\n"
        "Delivery key: e38bf4fdf41785904ce5f8e7b02bd6016011a0064fbcaca41cc35eb4d8297859:climate",
        "due": "2026-12-18T17:00:00.000Z",
        "idLabels": [LABEL_IDS["Priority: High"], LABEL_IDS["climate"]],
    }


def test_due_date_follows_the_priority():
    assert due_date("High", TODAY) == "2026-12-18T17:00:00.000Z"
    assert due_date("Review", TODAY) == "2026-12-19T17:00:00.000Z"
    assert due_date("Medium", TODAY) == "2026-12-20T17:00:00.000Z"
    assert due_date("Low", TODAY) == "2026-12-24T17:00:00.000Z"


def test_board_needs_4_priority_13_category_and_room_unknown_labels():
    labels = all_labels()
    assert len(labels) == 18
    assert labels["Room unknown"] == "yellow"
    assert labels["Priority: High"] == "red"

