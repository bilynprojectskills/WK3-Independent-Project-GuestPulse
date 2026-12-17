"""Tests for src/privacy.py. Made-up text only."""

from src.privacy import clean_for_llm, load_approvals, write_approval_sheet


def test_email_is_removed():
    assert clean_for_llm("Write to anna.smith@example.com please") == "Write to [REMOVED] please"


def test_phone_number_is_removed():
    assert clean_for_llm("Call +44 20 7946 0000 for help") == "Call [REMOVED] for help"


def test_room_number_is_removed_but_the_word_stays():
    assert clean_for_llm("The room 138 is small") == "The room [REMOVED] is small"
    assert clean_for_llm("Stayed in Room no 23") == "Stayed in Room [REMOVED]"


def test_normal_text_is_unchanged():
    text = "Woken at 6 30 by noise, paid 40 pounds, the room was very small"
    assert clean_for_llm(text) == text


def test_only_yes_counts_as_approved(tmp_path):
    sheet = tmp_path / "approval.csv"
    sheet.write_text("review_id,approved\nA,yes\nB,no\nC,\nD, YES \n", encoding="utf-8")
    assert load_approvals(sheet) == {"A", "D"}


def test_missing_sheet_means_nothing_is_approved(tmp_path):
    assert load_approvals(tmp_path / "missing.csv") == set()


def test_existing_sheet_is_never_overwritten(tmp_path):
    sheet = tmp_path / "approval.csv"
    sheet.write_text("already typed approvals", encoding="utf-8")
    try:
        write_approval_sheet([], str(sheet))
        assert False, "should have stopped"
    except SystemExit:
        pass
    assert sheet.read_text(encoding="utf-8") == "already typed approvals"


# --- Privacy scan (decisions.md, 17 December 2026). All texts are made up. ---

from src.privacy import count_removed, find_privacy_risks  # noqa: E402


def scan(negative, positive=""):
    return find_privacy_risks({"negative_review": negative, "positive_review": positive})


def test_clean_review_passes_the_scan():
    assert scan("The shower was cold", "Great location") == []


def test_name_health_and_occasion_are_flagged():
    assert scan("Our waiter was called Tom") == ["may contain a name"]
    assert scan("I am allergic to nuts") == ["may contain a health detail"]
    assert scan("We came for our anniversary") == ["may mention a private occasion"]


def test_removed_details_are_counted():
    assert count_removed({"negative_review": "room [REMOVED] was cold", "positive_review": "call [REMOVED]"}) == 2
