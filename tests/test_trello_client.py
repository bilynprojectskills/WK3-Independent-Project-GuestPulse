"""Tests for src/trello_client.py.

They use FakeTrello only, so they make no internet calls.
"""

from src.trello_client import FakeTrello, check_card, send_card

# A made-up list ID that plays the role of an approved Trello list.
LIST_ID = "0123456789abcdef01234567"
ALLOWED = [LIST_ID]


def good_card():
    """A valid made-up card, like the example in contracts.md."""
    return {
        "idList": LIST_ID,
        "name": "[DEMO][High] Investigate: climate",
        "desc": "Review date: 2017-07-12\nCategory: climate\nGuest wrote: \"the AC was broken\"\n"
        "Historical review. Check whether the problem still exists.\nDelivery key: abc123:climate",
        "due": "2026-12-18T17:00:00.000Z",
        "idLabels": ["000000000000000000000001", "000000000000000000000002"],
    }


def test_good_card_is_delivered_with_an_id():
    trello = FakeTrello()
    answer = send_card(good_card(), trello, ALLOWED, wait_seconds=0)
    assert answer["status"] == "DELIVERED"
    assert answer["card_id"] is not None
    assert len(trello.cards) == 1


def test_good_card_has_no_problems():
    assert check_card(good_card(), ALLOWED) == []


def test_card_without_due_date_is_never_sent():
    card = good_card()
    del card["due"]
    trello = FakeTrello()
    answer = send_card(card, trello, ALLOWED, wait_seconds=0)
    assert answer["status"] == "OUTPUT_INVALID"
    assert "due" in answer["message"]
    assert trello.calls == 0


def test_card_with_a_label_from_another_board_is_never_sent():
    allowed_labels = ["000000000000000000000001"]  # the second label is not on the board
    assert check_card(good_card(), ALLOWED, allowed_labels) == ["a label is not on the test board"]


def test_card_without_labels_is_never_sent():
    card = good_card()
    card["idLabels"] = []
    assert check_card(card, ALLOWED) == ["idLabels must hold 2 labels"]


def test_rejected_example_from_contracts_is_never_sent():
    card = {"idList": LIST_ID, "name": "[DEMO][Urgent] Investigate: climate", "desc": ""}
    trello = FakeTrello()
    answer = send_card(card, trello, ALLOWED, wait_seconds=0)
    assert answer["status"] == "OUTPUT_INVALID"
    assert "Urgent" in answer["message"]
    assert "desc is empty" in answer["message"]
    assert trello.calls == 0  # Trello was never contacted


def test_unknown_list_is_never_sent():
    card = good_card()
    card["idList"] = "ffffffffffffffffffffffff"
    trello = FakeTrello()
    answer = send_card(card, trello, ALLOWED, wait_seconds=0)
    assert answer["status"] == "OUTPUT_INVALID"
    assert trello.calls == 0


def test_card_without_delivery_key_is_never_sent():
    card = good_card()
    card["desc"] = "Category: climate"
    answer = send_card(card, FakeTrello(), ALLOWED, wait_seconds=0)
    assert answer["status"] == "OUTPUT_INVALID"


def test_extra_field_is_not_allowed():
    card = good_card()
    card["due"] = "2017-07-20"
    answer = send_card(card, FakeTrello(), ALLOWED, wait_seconds=0)
    assert answer["status"] == "OUTPUT_INVALID"


def test_refused_key_stops_with_auth_error():
    answer = send_card(good_card(), FakeTrello(fail_with=401), ALLOWED, wait_seconds=0)
    assert answer["status"] == "DELIVERY_AUTH"


def test_refused_card_is_not_retried():
    trello = FakeTrello(fail_with=400)
    answer = send_card(good_card(), trello, ALLOWED, wait_seconds=0)
    assert answer["status"] == "DELIVERY_REJECTED"
    assert trello.calls == 1


def test_too_many_requests_once_then_success():
    trello = FakeTrello(fail_with=429, fail_times=1)
    answer = send_card(good_card(), trello, ALLOWED, wait_seconds=0)
    assert answer["status"] == "DELIVERED"
    assert trello.calls == 2  # one refused try, one successful try
    assert len(trello.cards) == 1  # still only one card


def test_too_many_requests_gives_up_after_three_retries():
    trello = FakeTrello(fail_with=429)
    answer = send_card(good_card(), trello, ALLOWED, wait_seconds=0)
    assert answer["status"] == "DELIVERY_RETRY"
    assert trello.calls == 4  # the first try plus 3 retries


def test_timeout_is_unknown_not_success():
    trello = FakeTrello(fail_with="timeout")
    answer = send_card(good_card(), trello, ALLOWED, wait_seconds=0)
    assert answer["status"] == "DELIVERY_UNKNOWN"
    assert answer["card_id"] is None
    assert trello.calls == 1  # never sent again blindly


def test_server_error_is_unknown():
    answer = send_card(good_card(), FakeTrello(fail_with=500), ALLOWED, wait_seconds=0)
    assert answer["status"] == "DELIVERY_UNKNOWN"


def test_answer_without_card_id_is_not_delivered():
    answer = send_card(good_card(), FakeTrello(fail_with="no_id"), ALLOWED, wait_seconds=0)
    assert answer["status"] == "DELIVERY_UNKNOWN"
    assert answer["card_id"] is None
