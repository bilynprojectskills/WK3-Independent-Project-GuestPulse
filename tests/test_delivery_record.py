"""Tests for the delivery record and duplicate control (contracts.md, section 3)."""

import os

from src.delivery_record import DeliveryRecord
from src.integration import fake_list_ids, process_review, run
from src.llm_transform import FakeLLM
from src.trello_client import FakeTrello, find_in_cards

# Made-up review with two complaints: cleanliness and climate.
REVIEW = {
    "row": 2,
    "review_id": "b" * 64,
    "review_date": "2017-07-12",
    "score": 4.5,
    "negative_review": "The bathroom was dirty and the AC was broken",
    "positive_review": "Friendly staff",
    "reservation_id": "R-1",  # the room is known, so these tests see only the team cards
}
ROOMS = {"R-1": "101"}


def send(review, llm, trello, record):
    return process_review(review, llm, trello, fake_list_ids(), None, wait_seconds=0, record=record, booking_rooms=ROOMS)


class FailSecondCallOnce(FakeTrello):
    """Creates the first card, gives no answer for the second (card not created), then works again."""

    def create_card(self, card):
        if self.calls == 1:
            self.calls = self.calls + 1
            return None, None
        return super().create_card(card)


def test_second_run_creates_no_new_cards_and_no_llm_call():
    trello = FakeTrello()
    record = DeliveryRecord()
    run("examples/input_valid.csv", live=False, sender=trello, wait_seconds=0, record=record)
    assert len(trello.cards) == 4  # 3 team cards + 1 "Find the room" card

    llm = FakeLLM()
    entries, problems = run("examples/input_valid.csv", live=False, llm=llm, sender=trello, wait_seconds=0, record=record)
    assert [e["status"] for e in entries] == ["DUPLICATE", "DUPLICATE", "DUPLICATE"]
    assert len(trello.cards) == 4  # still 4: no new card
    assert llm.calls == 0  # no tokens spent on the second run


def test_record_is_kept_after_a_restart(tmp_path):
    path = str(tmp_path / "delivery_record.json")
    trello = FakeTrello()
    send(REVIEW, FakeLLM(), trello, DeliveryRecord(path))

    # A new run reads the record from the file again.
    llm = FakeLLM()
    entry = send(REVIEW, llm, trello, DeliveryRecord(path))
    assert entry["status"] == "DUPLICATE"
    assert llm.calls == 0
    assert len(trello.cards) == 2


def test_review_without_complaint_is_not_sent_to_the_llm_again():
    review = dict(REVIEW, review_id="c" * 64, negative_review="", positive_review="Lovely stay")
    record = DeliveryRecord()
    first = send(review, FakeLLM(), FakeTrello(), record)
    assert first["status"] == "NO_ACTION"

    llm = FakeLLM()
    second = send(review, llm, FakeTrello(), record)
    assert second["status"] == "DUPLICATE"
    assert llm.calls == 0


def test_planned_cards_are_saved_before_sending():
    record = DeliveryRecord()
    send(REVIEW, FakeLLM(), FakeTrello(fail_with=401), record)
    saved = record.get(REVIEW["review_id"])
    assert [c["category"] for c in saved["cards"]] == ["cleanliness", "climate"]
    assert saved["cards"][0]["status"] == "DELIVERY_AUTH"
    assert saved["cards"][1]["status"] == "PLANNED"  # the run stopped before this card


def test_only_the_missing_card_is_sent_again_without_the_llm():
    trello = FailSecondCallOnce()
    record = DeliveryRecord()
    first = send(REVIEW, FakeLLM(), trello, record)
    assert first["status"] == "PARTLY_DELIVERED"
    assert len(trello.cards) == 1

    llm = FakeLLM()
    second = send(REVIEW, llm, trello, record)
    assert second["status"] == "DELIVERED"
    assert [c["category"] for c in second["cards"]] == ["climate"]  # only the missing one
    assert len(trello.cards) == 2
    assert llm.calls == 0  # the saved plan is used, not a new LLM answer


def test_card_created_during_a_timeout_is_found_not_sent_twice():
    # The first card is created, but Trello gives no answer: GuestPulse does not know it exists.
    trello = FakeTrello(fail_with="timeout_after_create", fail_times=1)
    record = DeliveryRecord()
    first = send(REVIEW, FakeLLM(), trello, record)
    assert [c["status"] for c in first["cards"]] == ["DELIVERY_UNKNOWN", "DELIVERED"]
    assert len(trello.cards) == 2

    calls_before = trello.calls
    second = send(REVIEW, FakeLLM(), trello, record)
    assert second["status"] == "DELIVERED"
    assert second["cards"][0]["card_id"] == trello.cards[0]["id"]
    assert trello.calls == calls_before  # found on the board, nothing sent
    assert len(trello.cards) == 2


def test_rejected_card_is_not_retried():
    trello = FakeTrello(fail_with=400)
    record = DeliveryRecord()
    send(REVIEW, FakeLLM(), trello, record)
    calls_before = trello.calls

    second = send(REVIEW, FakeLLM(), trello, record)
    assert second["status"] == "DELIVERY_REJECTED"
    assert trello.calls == calls_before  # a person must check it first


def test_search_matches_the_exact_delivery_key():
    cards = [
        {"id": "1", "desc": "Category: other\nDelivery key: abc:other_text"},
        {"id": "2", "desc": "Category: other\nDelivery key: abc:other"},
    ]
    assert find_in_cards(cards, "abc:other")["id"] == "2"
    assert find_in_cards(cards, "abc:noise") is None


def test_dry_run_never_writes_the_real_record(tmp_path, monkeypatch):
    valid = os.path.abspath("examples/input_valid.csv")
    monkeypatch.chdir(tmp_path)
    run(valid, live=False, wait_seconds=0)
    assert not os.path.exists("data/delivery_record.json")


def test_every_delivered_card_gets_the_checklist():
    trello = FakeTrello()
    send(REVIEW, FakeLLM(), trello, DeliveryRecord())
    assert len(trello.checklists) == 2
    for card in trello.cards:
        assert trello.checklists[card["id"]][0] == "Check whether the problem still exists"


def test_failed_checklist_is_added_next_run_without_a_new_card():
    record = DeliveryRecord()
    trello = FakeTrello(fail_with="checklist")
    first = send(REVIEW, FakeLLM(), trello, record)
    assert first["status"] == "DELIVERED"  # the cards exist, so they are never sent twice
    assert "checklist missing" in first["message"]
    assert len(trello.checklists) == 0

    trello.checklist_fails = False  # Trello works again
    llm = FakeLLM()
    send(REVIEW, llm, trello, record)
    assert len(trello.cards) == 2  # no new card
    assert len(trello.checklists) == 2  # both checklists added now
    assert llm.calls == 0
    assert send(REVIEW, llm, trello, record)["status"] == "DUPLICATE"


def test_old_cards_without_a_checklist_field_are_left_alone():
    # Cards delivered before 17 December 2026 have no "checklist" field. They must not be changed.
    record = DeliveryRecord()
    record.reviews[REVIEW["review_id"]] = {
        "row": 2, "no_action": False, "time": "2026-12-16T13:30:00",
        "cards": [{"delivery_key": "x:climate", "category": "climate", "list": "Maintenance", "card": {},
                   "status": "DELIVERED", "card_id": "6b0000000000000000000001", "time": "2026-12-16T13:30:00"}],
    }
    trello = FakeTrello()
    assert send(REVIEW, FakeLLM(), trello, record)["status"] == "DUPLICATE"
    assert trello.checklists == {}


def test_cards_carry_a_due_date_and_two_labels():
    trello = FakeTrello()
    send(REVIEW, FakeLLM(), trello, DeliveryRecord())
    for card in trello.cards:
        assert card["due"].endswith("T17:00:00.000Z")
        assert len(card["idLabels"]) == 2

