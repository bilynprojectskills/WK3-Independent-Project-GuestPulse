"""Run the full GuestPulse flow: CSV -> checks -> privacy -> LLM -> checks -> Trello.

Dry run (default): fake LLM and fake Trello. No internet calls, no cost.
    python -m src.integration --input examples/input_valid.csv --dry-run

Test board: real OpenAI and the real Trello test board. Only approved reviews are sent.
    python -m src.integration --input data/ParkGrand_100.csv --limit 1 --test-board

Live runs keep a delivery record in data/delivery_record.json (private). A second
run of the same reviews creates no new cards and makes no LLM calls.
"""

import argparse
import json
import os
from datetime import datetime

from src.delivery_record import DeliveryRecord, is_finished, needs_checklist, needs_links
from src.input_validation import load_reviews
from src.llm_transform import FakeLLM, OpenAILLM
from src.output_validation import ROOM_CATEGORIES, ROOM_COMMENT, ROOM_LOOKUP, all_labels, checklist_items, build_card, build_room_lookup_card, check_llm_answer
from src.privacy import clean_review, count_removed, load_approvals
from src.room_details import load_booking_rooms
from src.trello_client import (
    LIST_NAMES,
    FakeTrello,
    RealTrello,
    check_card,
    fake_label_ids,
    load_trello_settings,
    send_card,
)


def fake_list_ids():
    """Made-up list IDs for dry runs, one per list."""
    ids = {}
    number = 1
    for name in LIST_NAMES:
        ids[name] = format(number, "024x")
        number = number + 1
    return ids


def process_review(review, llm, sender, list_ids, approved_ids, wait_seconds=2, record=None, label_ids=None, today=None,
                   booking_rooms=None, on_step=None):
    """Run one accepted review through the flow. Returns a log entry without any review text.

    on_step: optional function(row, step, text). The web app uses it to show each step live.
    The text may contain the guest's words, so it is shown on screen only, never logged.
    """

    def tell(step, text):
        if on_step is not None:
            on_step(review["row"], step, text)

    if record is None:
        record = DeliveryRecord()  # in memory only
    if label_ids is None:
        label_ids = fake_label_ids()
    allowed_lists = list(list_ids.values())
    allowed_labels = list(label_ids.values())
    review_id = review["review_id"]
    entry_log = {
        "row": review["row"],
        "review_id": review_id[:12],  # a short form is enough to find it again
        "status": "",
        "tokens": 0,
        "cards": [],
        "message": "",
    }

    # 0. Duplicates: look in the delivery record before anything else (contract rule 1).
    saved = record.get(review_id)
    if saved is not None and is_finished(saved):
        entry_log["status"] = "DUPLICATE"
        entry_log["message"] = "already finished in an earlier run, no LLM call, no new card"
        tell("done", "Already done in an earlier run: no AI call, no new card")
        return entry_log

    if saved is None:
        # 1. Privacy: only reviews the owner approved may leave the computer.
        if approved_ids is not None and review_id not in approved_ids:
            entry_log["status"] = "PRIVACY_HOLD"
            entry_log["message"] = "not approved for the LLM"
            tell("privacy", "Not approved: held on this computer, never sent")
            return entry_log

        # 2. Only the two cleaned texts go to the LLM.
        cleaned = clean_review(review)
        removed = count_removed(cleaned)
        tell("privacy", str(removed) + " personal detail(s) removed" if removed else "No contact details or room numbers found")
        tell("ai", "Reading the review…")
        answer_text, tokens, error = llm.extract(cleaned)
        entry_log["tokens"] = tokens
        if error is not None:
            entry_log["status"] = "LLM_UNAVAILABLE"
            entry_log["message"] = error
            tell("ai", "No answer: " + error)
            return entry_log
        tell("ai", "Answered (" + str(tokens) + " tokens)")

        # 3. Check the answer. One bad complaint rejects the whole answer.
        checked = check_llm_answer(answer_text, [cleaned["negative_review"], cleaned["positive_review"]])
        if checked["status"] == "NO_ACTION":
            record.save_no_action(review_id, review["row"])
            tell("check", "No complaint found: nothing to do")
        if checked["status"] != "OK":
            entry_log["status"] = checked["status"]
            entry_log["message"] = checked["message"]
            if checked["status"] != "NO_ACTION":
                tell("check", "Answer rejected (" + checked["status"] + "): " + checked["message"])
            return entry_log
        found = []
        for issue in checked["issues"]:
            found.append(issue["category"] + ': "' + issue["evidence"] + '"')
        tell("check", "Every quote found word for word. " + "; ".join(found))

        # 4. Build and check all cards before sending any of them.
        planned = []
        for issue in checked["issues"]:
            card, delivery_key, list_name = build_card(review, issue, list_ids, label_ids, today, booking_rooms)
            problems = check_card(card, allowed_lists, allowed_labels)
            if len(problems) > 0:
                entry_log["status"] = "OUTPUT_INVALID"
                entry_log["message"] = ", ".join(problems)
                return entry_log
            planned.append({"card": card, "delivery_key": delivery_key, "list": list_name, "category": issue["category"]})

        # A room complaint with no known room: Management gets a "Find the room" card too.
        lookup = build_room_lookup_card(review, checked["issues"], list_ids, label_ids, today, booking_rooms)
        if lookup is not None:
            card, delivery_key, list_name = lookup
            problems = check_card(card, allowed_lists, allowed_labels)
            if len(problems) > 0:
                entry_log["status"] = "OUTPUT_INVALID"
                entry_log["message"] = ", ".join(problems)
                return entry_log
            planned.append({"card": card, "delivery_key": delivery_key, "list": list_name, "category": ROOM_LOOKUP})

        for item in planned:
            tell("route", describe_card(item))

        # 5. Save the planned cards before the first one is sent (contract rule 4).
        record.save_planned(review_id, review["row"], planned)
        saved = record.get(review_id)
    else:
        # An earlier run stopped halfway. Send only the missing cards, from the saved
        # plan, without asking the LLM again (contract rule 3).
        entry_log["message"] = "continued from an earlier run"

    # 6. Send the cards that are not delivered yet.
    for planned_card in saved["cards"]:
        if planned_card["status"] == "DELIVERED":
            # Delivered: never send it again. Only add the checklist if an earlier run could not.
            if needs_checklist(planned_card):
                add_checklist(record, review_id, planned_card, sender, entry_log)
            continue
        if planned_card["status"] == "DELIVERY_REJECTED":
            continue  # a person must check it, do not retry

        if planned_card["status"] == "DELIVERY_UNKNOWN":
            # The card may exist already. Search the board before sending again.
            found_status, found = sender.find_card(planned_card["delivery_key"])
            if found_status is None:
                answer = {"status": "DELIVERY_UNKNOWN", "card_id": None, "message": "the board could not be searched, nothing sent"}
            elif found is not None:
                answer = {"status": "DELIVERED", "card_id": found["id"], "message": "found on the board, not sent again"}
            else:
                answer = send_card(planned_card["card"], sender, allowed_lists, wait_seconds, allowed_labels)
        else:
            answer = send_card(planned_card["card"], sender, allowed_lists, wait_seconds, allowed_labels)

        record.save_card_result(review_id, planned_card["delivery_key"], answer["status"], answer["card_id"])
        tell("trello", planned_card["list"] + ": " + ("card created" if answer["status"] == "DELIVERED" else answer["status"]))
        if answer["status"] == "DELIVERED":
            planned_card["card_id"] = answer["card_id"]
            add_checklist(record, review_id, planned_card, sender, entry_log)
        entry_log["cards"].append(
            {
                "category": planned_card["category"],
                "list": planned_card["list"],
                "status": answer["status"],
                "card_id": answer["card_id"],
                "delivery_key": planned_card["delivery_key"][:12] + "..." + planned_card["category"],
            }
        )
        if answer["status"] != "DELIVERED":
            entry_log["message"] = answer["message"]
        if answer["status"] == "DELIVERY_AUTH":
            break

    # 7. Room not known: link the Management card and the team cards both ways, and start the
    # conversation on the team card, so both teams work in the same card.
    link_room_lookup(record, review_id, saved, sender, entry_log)
    if entry_log.get("linked"):
        tell("trello", "Team card and Management card linked; first comment written")

    # Decide the review's status from what really happened to all its cards.
    statuses = [card["status"] for card in saved["cards"]]
    delivered = statuses.count("DELIVERED")
    if delivered == len(statuses):
        entry_log["status"] = "DELIVERED"
    elif delivered > 0:
        entry_log["status"] = "PARTLY_DELIVERED"  # the delivered cards stay; only the others need a retry
    else:
        entry_log["status"] = [s for s in statuses if s != "DELIVERED"][0]  # nothing delivered: show the first error
    return entry_log


def add_checklist(record, review_id, planned_card, sender, entry_log):
    """Add the "Next steps" checklist to a delivered card and save the result.

    If Trello fails, the card stays delivered (it is never sent twice) and the next run adds the checklist.
    """
    if sender.add_checklist(planned_card["card_id"], checklist_items(planned_card["category"])):
        record.save_checklist(review_id, planned_card["delivery_key"], "ADDED")
    else:
        record.save_checklist(review_id, planned_card["delivery_key"], "MISSING")
        entry_log["message"] = "checklist missing on a card, the next run adds it"


def link_room_lookup(record, review_id, saved, sender, entry_log):
    """Link a delivered "Find the room" card to its team cards, once all of them exist."""
    lookup_cards = [card for card in saved["cards"] if card["category"] == ROOM_LOOKUP]
    if len(lookup_cards) == 0:
        return
    lookup = lookup_cards[0]
    if lookup["status"] != "DELIVERED" or not needs_links(lookup):
        return
    team_cards = [card for card in saved["cards"] if card["category"] in ROOM_CATEGORIES]
    for card in team_cards:
        if card["status"] != "DELIVERED":
            return  # wait until every team card exists; the next run links them
    if sender.link_cards(lookup["card_id"], [card["card_id"] for card in team_cards], ROOM_COMMENT):
        record.save_links(review_id, lookup["delivery_key"], "ADDED")
        entry_log["linked"] = True
    else:
        record.save_links(review_id, lookup["delivery_key"], "MISSING")
        entry_log["message"] = "links between the cards missing, the next run adds them"


def describe_card(item):
    """One line about a planned card, for example "Security · High · due 2026-12-18 · Room: not known"."""
    lines = item["card"]["desc"].splitlines()
    priority = [line for line in lines if line.startswith("Priority: ")][0][len("Priority: "):]
    room = [line for line in lines if line.startswith("Room: ")]
    guest = [line for line in lines if line.startswith("Guest: ")]
    text = item["list"] + " · " + priority
    if item["category"] == ROOM_LOOKUP:
        return text + " · Find the room" + (" · " + guest[0] if guest else "")
    return text + " · " + item["category"] + (" · " + guest[0] if guest else "") + (" · " + room[0] if room else "")


def read_board_labels(sender):
    """Read the label IDs from the board and stop if a label GuestPulse needs is missing."""
    status, label_ids = sender.get_labels()
    if status is None:
        raise SystemExit("Could not read the labels of the test board.")
    missing = [name for name in all_labels() if name not in label_ids]
    if missing:
        raise SystemExit("Labels missing on the test board: " + ", ".join(missing) + ". Run: python -m src.trello_client --setup-labels")
    return label_ids


def take_run_lock(lock_path):
    """Stop if another live run is going on, otherwise mark that this run has started.

    Two live runs at the same time could both write the delivery record, and one
    could overwrite what the other saved. This happened once on 17 December 2026.
    """
    folder = os.path.dirname(lock_path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    try:
        # "x" creates the file only if it does not exist yet, in one step.
        with open(lock_path, "x", encoding="utf-8") as file:
            file.write(datetime.now().isoformat(timespec="seconds"))
    except FileExistsError:
        with open(lock_path, encoding="utf-8") as file:
            started = file.read().strip()
        raise SystemExit(
            "Another live run is going on (started " + started + "). Wait for it to finish. "
            "If no run is going on, the last one crashed: delete " + lock_path + " and try again."
        )


def free_run_lock(lock_path):
    if os.path.exists(lock_path):
        os.remove(lock_path)


def run(input_path, live, limit=None, approval_path="data/approval.csv", llm=None, sender=None, wait_seconds=2,
        record=None, record_path="data/delivery_record.json", rooms_path=None, lock_path="data/run.lock",
        approved_ids=None, on_step=None):
    """Run the flow on a file. Returns (log entries, input_problems).

    rooms_path: optional booking system export (reservation_id, room_number, optional guest_name).
    approved_ids: optional set of approved review IDs (the web app). If not given, a live run
        reads approval_path and a dry run needs no approval.
    on_step: optional function(row, step, text) to follow each step live (the web app).
    A live run holds a lock (lock_path) from start to end, so two live runs never overlap.
    """
    accepted, problems = load_reviews(input_path)
    if limit is not None:
        accepted = accepted[:limit]
    booking_rooms = load_booking_rooms(rooms_path) if rooms_path else {}

    if not live:
        list_ids = fake_list_ids()
        llm = llm or FakeLLM()
        sender = sender or FakeTrello()
        # A dry run sends nothing anywhere, so no approval is needed, unless the web app gives one.
        record = record or DeliveryRecord()  # in memory only: a dry run never touches the real record
        label_ids = fake_label_ids()
        entries = run_reviews(accepted, llm, sender, list_ids, approved_ids, wait_seconds, record, label_ids, booking_rooms,
                              on_step)
        return entries, problems

    # Live: take the lock before the delivery record is read, and always give it back.
    take_run_lock(lock_path)
    try:
        settings = load_trello_settings()
        list_ids = settings["list_ids"]
        llm = llm or OpenAILLM()
        sender = sender or RealTrello(settings["TRELLO_API_KEY"], settings["TRELLO_TOKEN"], settings["TRELLO_BOARD_ID"])
        if approved_ids is None:
            approved_ids = load_approvals(approval_path)
        record = record or DeliveryRecord(record_path)
        label_ids = read_board_labels(sender)
        entries = run_reviews(accepted, llm, sender, list_ids, approved_ids, wait_seconds, record, label_ids, booking_rooms,
                              on_step)
    finally:
        free_run_lock(lock_path)  # also when the run stops with an error
    return entries, problems


def run_reviews(accepted, llm, sender, list_ids, approved_ids, wait_seconds, record, label_ids, booking_rooms, on_step=None):
    """Send each accepted review through the flow. Stops early if Trello refuses the key."""
    entries = []
    for review in accepted:
        entry = process_review(review, llm, sender, list_ids, approved_ids, wait_seconds, record, label_ids,
                               booking_rooms=booking_rooms, on_step=on_step)
        entries.append(entry)
        # A refused key would fail for every review: stop the run.
        if any(card["status"] == "DELIVERY_AUTH" for card in entry["cards"]):
            break
    return entries


def print_summary(records, problems, live):
    print("Mode:", "TEST BOARD (real OpenAI and Trello)" if live else "DRY RUN (fake LLM and fake Trello)")
    print()
    for problem in problems:
        print("  row", problem["row"], "|", problem["code"], "|", problem["message"])
    for record in records:
        line = "  row " + str(record["row"]) + " | " + record["status"]
        if record["cards"]:
            line = line + " | cards: " + ", ".join(c["category"] + " -> " + c["list"] for c in record["cards"])
        elif record["message"]:
            line = line + " | " + record["message"]
        print(line)

    cards = [card for record in records for card in record["cards"] if card["status"] == "DELIVERED"]
    print()
    print("Reviews checked :", len(records) + len(problems))
    print("Input problems  :", len(problems))
    print("Sent to the LLM :", sum(1 for r in records if r["status"] not in ("PRIVACY_HOLD", "DUPLICATE") and r["message"] != "continued from an earlier run"))
    print("Cards delivered :", len(cards), "(new in this run)")
    print("Tokens used     :", sum(r["tokens"] for r in records))


def save_log(records, problems, live):
    """Save the run to logs/ (ignored by git). It holds codes and IDs, never review text."""
    os.makedirs("logs", exist_ok=True)
    name = "logs/run_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".json"
    with open(name, "w", encoding="utf-8") as file:
        json.dump({"live": live, "input_problems": problems, "reviews": records}, file, indent=2)
    return name


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run GuestPulse.")
    parser.add_argument("--input", required=True, help="CSV file with reviews")
    parser.add_argument("--limit", type=int, help="only the first N accepted reviews")
    parser.add_argument("--dry-run", action="store_true", help="fake LLM and fake Trello (the default)")
    parser.add_argument("--test-board", action="store_true", help="real OpenAI and the real Trello test board")
    parser.add_argument("--approval", default="data/approval.csv", help="approval sheet for live runs")
    parser.add_argument("--rooms", help="booking system export: reservation_id, room_number, guest_name (optional)")
    args = parser.parse_args()

    if args.dry_run and args.test_board:
        raise SystemExit("Choose either --dry-run or --test-board, not both.")
    live = args.test_board  # without --test-board, it is always a dry run

    records, problems = run(args.input, live, args.limit, args.approval, rooms_path=args.rooms)
    print_summary(records, problems, live)
    print("Log saved       :", save_log(records, problems, live))
