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
}


def test_dry_run_on_valid_examples():
    trello = FakeTrello()
    records, problems = run("examples/input_valid.csv", live=False, sender=trello, wait_seconds=0)
    statuses = [r["status"] for r in records]
    assert statuses == ["DELIVERED", "DELIVERED", "NO_ACTION"]
    assert [c["list"] for c in records[0]["cards"]] == ["Housekeeping", "Maintenance"]
    assert len(trello.cards) == 3  # 2 for the mixed review, 1 for the hidden complaint, 0 for praise


def test_dry_run_on_invalid_examples_sends_only_the_valid_row():
    trello = FakeTrello()
    records, problems = run("examples/input_invalid.csv", live=False, sender=trello, wait_seconds=0)
    assert len(problems) == 7
    assert len(records) == 1


def test_unapproved_review_never_reaches_the_llm():
    llm = FakeLLM()
    record = process_review(REVIEW, llm, FakeTrello(), fake_list_ids(), approved_ids=set(), wait_seconds=0)
    assert record["status"] == "PRIVACY_HOLD"
    assert llm.calls == 0


def test_bad_llm_answer_creates_no_cards():
    trello = FakeTrello()
    llm = FakeLLM(answer_text="Sorry, I cannot help with that.")
    record = process_review(REVIEW, llm, trello, fake_list_ids(), approved_ids=None, wait_seconds=0)
    assert record["status"] == "LLM_JSON"
    assert trello.calls == 0


def test_trello_failure_is_reported_not_hidden():
    record = process_review(REVIEW, FakeLLM(), FakeTrello(fail_with="timeout"), fake_list_ids(), None, wait_seconds=0)
    assert record["status"] == "DELIVERY_UNKNOWN"
    assert all(card["card_id"] is None for card in record["cards"])


def test_records_contain_no_review_text():
    record = process_review(REVIEW, FakeLLM(), FakeTrello(), fake_list_ids(), None, wait_seconds=0)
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
    record = process_review(REVIEW, FakeLLM(), trello, fake_list_ids(), None, wait_seconds=0)
    assert record["status"] == "PARTLY_DELIVERED"
    assert [c["status"] for c in record["cards"]] == ["DELIVERED", "DELIVERY_UNKNOWN"]
    assert len(trello.cards) == 1
