"""Tests for src/integration.py: the full flow with fake LLM and fake Trello."""

from src.integration import fake_list_ids, process_review, run
from src.llm_transform import FakeLLM
from src.trello_client import FakeTrello

REVIEW = {
    "row": 2,
    "review_id": "a" * 64,
    "review_date": "2017-07-12",
    "score": 4.5,
    "negative_review": "The bathroom was dirty and the AC was broken",
    "positive_review": "Friendly staff",
    "reservation_id": "R-1",  # the room is known, so these tests see only the team cards
}
ROOMS = {"R-1": "101"}


def test_dry_run_on_valid_examples():
    trello = FakeTrello()
    records, problems = run("examples/input_valid.csv", live=False, sender=trello, wait_seconds=0)
    statuses = [r["status"] for r in records]
    assert statuses == ["DELIVERED", "DELIVERED", "NO_ACTION"]
    # The mixed review has no room, so Management also gets a "Find the room" card.
    assert [c["list"] for c in records[0]["cards"]] == ["Housekeeping", "Maintenance", "Management"]
    assert len(trello.cards) == 4  # 3 for the mixed review, 1 for the hidden complaint, 0 for praise


def test_dry_run_on_invalid_examples_sends_only_the_valid_row():
    trello = FakeTrello()
    records, problems = run("examples/input_invalid.csv", live=False, sender=trello, wait_seconds=0)
    assert len(problems) == 7
    assert len(records) == 1


def test_unapproved_review_never_reaches_the_llm():
    llm = FakeLLM()
    record = process_review(REVIEW, llm, FakeTrello(), fake_list_ids(), approved_ids=set(), wait_seconds=0, booking_rooms=ROOMS)
    assert record["status"] == "PRIVACY_HOLD"
    assert llm.calls == 0


def test_bad_llm_answer_creates_no_cards():
    trello = FakeTrello()
    llm = FakeLLM(answer_text="Sorry, I cannot help with that.")
    record = process_review(REVIEW, llm, trello, fake_list_ids(), approved_ids=None, wait_seconds=0, booking_rooms=ROOMS)
    assert record["status"] == "LLM_JSON"
    assert trello.calls == 0


def test_trello_failure_is_reported_not_hidden():
    record = process_review(REVIEW, FakeLLM(), FakeTrello(fail_with="timeout"), fake_list_ids(), None, wait_seconds=0, booking_rooms=ROOMS)
    assert record["status"] == "DELIVERY_UNKNOWN"
    assert all(card["card_id"] is None for card in record["cards"])


def test_records_contain_no_review_text():
    record = process_review(REVIEW, FakeLLM(), FakeTrello(), fake_list_ids(), None, wait_seconds=0, booking_rooms=ROOMS)
    assert "bathroom" not in str(record)


class FirstCardOnlyTrello(FakeTrello):
    """Creates the first card, then times out."""

    def create_card(self, card):
        if self.calls >= 1:
            self.calls = self.calls + 1
            return None, None
        return super().create_card(card)


def test_first_card_kept_when_second_card_fails():
    trello = FirstCardOnlyTrello()
    record = process_review(REVIEW, FakeLLM(), trello, fake_list_ids(), None, wait_seconds=0, booking_rooms=ROOMS)
    assert record["status"] == "PARTLY_DELIVERED"
    assert [c["status"] for c in record["cards"]] == ["DELIVERED", "DELIVERY_UNKNOWN"]
    assert len(trello.cards) == 1


def test_run_stops_when_a_label_is_missing_on_the_board():
    import pytest

    from src.integration import read_board_labels

    trello = FakeTrello()
    del trello.labels["Priority: High"]
    with pytest.raises(SystemExit) as stop:
        read_board_labels(trello)
    assert "Priority: High" in str(stop.value)
    assert "--setup-labels" in str(stop.value)


def test_second_live_run_stops_while_the_first_holds_the_lock(tmp_path):
    import pytest

    from src.integration import free_run_lock, take_run_lock

    lock = str(tmp_path / "run.lock")
    take_run_lock(lock)
    with pytest.raises(SystemExit) as stop:
        take_run_lock(lock)  # a second run at the same time
    assert "Another live run is going on" in str(stop.value)
    free_run_lock(lock)
    take_run_lock(lock)  # after the first run ends, a new run may start
    free_run_lock(lock)


def test_dry_run_needs_no_lock(tmp_path):
    lock = tmp_path / "run.lock"
    lock.write_text("2026-12-17T15:02:16")  # even a leftover lock does not block a dry run
    records, problems = run("examples/input_valid.csv", live=False, sender=FakeTrello(), wait_seconds=0, lock_path=str(lock))
    assert len(records) == 3


def test_each_step_can_be_followed_live_and_unapproved_reviews_stay_held():
    steps = []
    records, problems = run("examples/input_valid.csv", live=False, sender=FakeTrello(), wait_seconds=0,
                            approved_ids=set(), on_step=lambda row, step, text: steps.append((row, step)))
    assert [r["status"] for r in records] == ["PRIVACY_HOLD"] * 3  # the web app's approvals apply in test mode too
    steps = []
    from src.input_validation import load_reviews

    ids = {review["review_id"] for review in load_reviews("examples/input_valid.csv")[0]}
    run("examples/input_valid.csv", live=False, sender=FakeTrello(), wait_seconds=0, approved_ids=ids,
        on_step=lambda row, step, text: steps.append((row, step)))
    row_2 = [step for row, step in steps if row == 2]
    assert row_2[:4] == ["privacy", "ai", "ai", "check"]
    assert "route" in row_2 and "trello" in row_2
