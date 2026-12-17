"""Tests for src/room_details.py. All reviews and rooms are made up."""

from datetime import date

from src.integration import fake_list_ids, process_review
from src.llm_transform import FakeLLM
from src.output_validation import build_card, build_room_lookup_card
from src.privacy import clean_review
from src.room_details import (
    find_guest,
    find_room_number_in_text,
    find_room_type,
    find_stay,
    load_booking_rooms,
    read_tags,
    room_lines,
)
from src.trello_client import FakeTrello, fake_label_ids

TAGS = "[' Leisure trip ', ' Couple ', ' Deluxe Double Room ', ' Stayed 2 nights ', ' Submitted from a mobile device ']"


def review(negative="The toilet did not flush", positive="Nice staff", tags="", reservation_id="", guest_name=""):
    return {
        "review_id": "c" * 64,
        "review_date": "2017-07-12",
        "negative_review": negative,
        "positive_review": positive,
        "tags": tags,
        "reservation_id": reservation_id,
        "guest_name": guest_name,
    }


def test_tags_give_room_type_and_stay():
    tags = read_tags(TAGS)
    assert find_room_type(tags) == "Deluxe Double Room"
    assert find_stay(tags) == "Leisure trip, Stayed 2 nights"


def test_room_number_written_by_the_guest_is_found():
    assert find_room_number_in_text(review(negative="The toilet in room 412 did not flush")) == "412"
    assert find_room_number_in_text(review()) is None


def test_booking_system_comes_before_the_guest_text():
    lines = room_lines(review(negative="room 412 was cold", reservation_id="R-1001"), {"R-1001": "215"})
    assert lines[1] == "Room: 215 (from the booking system)"


def test_guest_text_is_used_when_the_booking_system_has_no_match():
    lines = room_lines(review(negative="room 412 was cold", reservation_id="R-9999"), {"R-1001": "215"})
    assert lines[1] == "Room: 412 (written by the guest)"


def test_unknown_room_is_said_plainly():
    assert room_lines(review()) == ["Guest: not known", "Room: not known", "Room type: not known"]


# --- Guest name (decisions.md, 17 December 2026) ---


def test_booking_system_name_comes_first():
    booking = {"R-1001": {"room": "215", "guest": "Sofia Marin"}}
    r = review(reservation_id="R-1001", guest_name="Someone Else")
    assert find_guest(r, booking) == "Sofia Marin (from the booking system)"
    assert room_lines(r, booking)[0] == "Guest: Sofia Marin (from the booking system)"


def test_review_file_name_is_used_when_the_booking_system_has_none():
    booking = {"R-1001": {"room": "215", "guest": ""}}
    assert find_guest(review(reservation_id="R-1001", guest_name="Tom Reed"), booking) == "Tom Reed (from the review)"
    assert find_guest(review(guest_name="Tom Reed")) == "Tom Reed (from the review)"


def test_guest_is_not_known_without_any_name():
    assert find_guest(review()) is None


def test_guest_name_never_reaches_the_llm():
    sent_to_llm = clean_review(review(guest_name="Tom Reed"))
    assert "Tom Reed" not in str(sent_to_llm)


def test_booking_file_with_guest_names_is_read(tmp_path):
    path = tmp_path / "bookings.csv"
    path.write_text("reservation_id,room_number,guest_name\nR-1,101,Ana Lopez\nR-2,102,\n", encoding="utf-8")
    bookings = load_booking_rooms(path)
    assert bookings["R-1"] == {"room": "101", "guest": "Ana Lopez"}
    assert bookings["R-2"] == {"room": "102", "guest": ""}


def test_room_number_reaches_the_card_but_never_the_llm():
    r = review(negative="The toilet in room 412 did not flush", tags=TAGS)
    sent_to_llm = clean_review(r)
    assert "412" not in sent_to_llm["negative_review"]  # privacy cleaning still removes it

    issue = {"category": "plumbing", "evidence": "The toilet in room"}
    card, key, list_name = build_card(r, issue, {"Maintenance": "0" * 24}, fake_label_ids(), date(2026, 12, 17))
    assert "Room: 412 (written by the guest)\nRoom type: Deluxe Double Room\nStay: Leisure trip, Stayed 2 nights\n" in card["desc"]


# --- "Find the room" card for Management (decisions.md, 17 December 2026) ---


LIST_IDS = fake_list_ids()


def test_room_complaint_without_a_room_gets_a_management_card():
    issues = [{"category": "security", "evidence": "x"}, {"category": "breakfast", "evidence": "y"}]
    card, key, list_name = build_room_lookup_card(review(tags=TAGS), issues, LIST_IDS, fake_label_ids(), date(2026, 12, 17))
    assert list_name == "Management"
    assert card["name"] == "[DEMO][High] Find the room: security"  # breakfast does not need a room
    assert card["due"] == "2026-12-18T17:00:00.000Z"  # as urgent as the security card
    assert "Team card: Security, [DEMO][High] Investigate: security\n" in card["desc"]
    assert "Room type: Deluxe Double Room\n" in card["desc"]
    assert key.endswith(":room_lookup")


def test_no_management_card_when_the_room_is_known():
    issues = [{"category": "security", "evidence": "x"}]
    assert build_room_lookup_card(review(reservation_id="R-1"), issues, LIST_IDS, fake_label_ids(), None, {"R-1": "215"}) is None
    assert build_room_lookup_card(review(negative="room 412 was cold"), issues, LIST_IDS, fake_label_ids()) is None


def test_no_management_card_for_complaints_outside_the_room():
    issues = [{"category": "breakfast", "evidence": "x"}, {"category": "check_in", "evidence": "y"}]
    assert build_room_lookup_card(review(), issues, LIST_IDS, fake_label_ids()) is None


def test_team_card_and_management_card_are_both_sent_with_their_own_checklists():
    trello = FakeTrello()
    made_up = review(negative="The bathroom was dirty and the AC was broken", positive="Friendly staff")
    made_up["row"] = 2
    entry = process_review(made_up, FakeLLM(), trello, LIST_IDS, None, wait_seconds=0)
    assert [c["list"] for c in entry["cards"]] == ["Housekeeping", "Maintenance", "Management"]
    lookup = trello.cards[-1]
    assert lookup["name"] == "[DEMO][High] Find the room: cleanliness, climate"
    assert trello.checklists[lookup["id"]][0].startswith("Find the booking")
    assert trello.checklists[trello.cards[0]["id"]][0] == "Check whether the problem still exists"


# --- Team card and "Find the room" card linked, one conversation (decisions.md, 17 December 2026) ---

from src.delivery_record import DeliveryRecord  # noqa: E402

NO_ROOM = {
    "row": 2,
    "review_id": "d" * 64,
    "review_date": "2017-07-12",
    "negative_review": "The bathroom was dirty and the AC was broken",
    "positive_review": "Friendly staff",
    "tags": TAGS,
    "reservation_id": "",
}


def test_team_cards_and_management_card_are_linked_with_a_first_comment():
    trello = FakeTrello()
    send = process_review(NO_ROOM, FakeLLM(), trello, LIST_IDS, None, wait_seconds=0, record=DeliveryRecord())
    assert send["status"] == "DELIVERED"
    housekeeping, maintenance, lookup = [card["id"] for card in trello.cards]
    for team_card in (housekeeping, maintenance):
        assert trello.attachments[team_card] == [lookup]  # team card -> Management card
        assert trello.comments[team_card][0].startswith("GuestPulse: the room is not known.")
    assert trello.attachments[lookup] == [housekeeping, maintenance]  # Management card -> team cards
    assert lookup not in trello.comments  # the conversation happens on the team card


def test_failed_links_are_added_next_run_without_new_cards():
    record = DeliveryRecord()
    trello = FakeTrello(fail_with="links")
    first = process_review(NO_ROOM, FakeLLM(), trello, LIST_IDS, None, wait_seconds=0, record=record)
    assert "links between the cards missing" in first["message"]
    assert trello.attachments == {}

    trello.links_fail = False  # Trello works again
    llm = FakeLLM()
    process_review(NO_ROOM, llm, trello, LIST_IDS, None, wait_seconds=0, record=record)
    assert len(trello.cards) == 3  # no new card
    assert len(trello.attachments) == 3
    assert llm.calls == 0
    again = process_review(NO_ROOM, llm, trello, LIST_IDS, None, wait_seconds=0, record=record)
    assert again["status"] == "DUPLICATE"


def test_no_links_while_a_team_card_is_missing():
    class SecondCardTimesOut(FakeTrello):
        def create_card(self, card):
            if self.calls == 1:
                self.calls = self.calls + 1
                return None, None  # the Maintenance card: no answer, not created
            return super().create_card(card)

    trello = SecondCardTimesOut()
    process_review(NO_ROOM, FakeLLM(), trello, LIST_IDS, None, wait_seconds=0, record=DeliveryRecord())
    assert trello.attachments == {}  # linking waits until every team card exists
