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

from src.delivery_record import DeliveryRecord, is_finished
from src.input_validation import load_reviews
from src.llm_transform import FakeLLM, OpenAILLM
from src.output_validation import build_card, check_llm_answer
from src.privacy import clean_review, load_approvals
from src.trello_client import LIST_NAMES, FakeTrello, RealTrello, check_card, load_trello_settings, send_card


def fake_list_ids():
    """Made-up list IDs for dry runs, one per list."""
    ids = {}
    number = 1
    for name in LIST_NAMES:
        ids[name] = format(number, "024x")
        number = number + 1
    return ids


def process_review(review, llm, sender, list_ids, approved_ids, wait_seconds=2, record=None):
    """Run one accepted review through the flow. Returns a log entry without any review text."""
    if record is None:
        record = DeliveryRecord()  # in memory only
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
        return entry_log

    if saved is None:
        # 1. Privacy: only reviews the owner approved may leave the computer.
        if approved_ids is not None and review_id not in approved_ids:
            entry_log["status"] = "PRIVACY_HOLD"
            entry_log["message"] = "not approved for the LLM"
            return entry_log

        # 2. Only the two cleaned texts go to the LLM.
        cleaned = clean_review(review)
        answer_text, tokens, error = llm.extract(cleaned)
        entry_log["tokens"] = tokens
        if error is not None:
            entry_log["status"] = "LLM_UNAVAILABLE"
            entry_log["message"] = error
            return entry_log

        # 3. Check the answer. One bad complaint rejects the whole answer.
        checked = check_llm_answer(answer_text, [cleaned["negative_review"], cleaned["positive_review"]])
        if checked["status"] == "NO_ACTION":
            record.save_no_action(review_id, review["row"])
        if checked["status"] != "OK":
            entry_log["status"] = checked["status"]
            entry_log["message"] = checked["message"]
            return entry_log

        # 4. Build and check all cards before sending any of them.
        planned = []
        for issue in checked["issues"]:
            card, delivery_key, list_name = build_card(review, issue, list_ids)
            problems = check_card(card, list(list_ids.values()))
            if len(problems) > 0:
                entry_log["status"] = "OUTPUT_INVALID"
                entry_log["message"] = ", ".join(problems)
                return entry_log
            planned.append({"card": card, "delivery_key": delivery_key, "list": list_name, "category": issue["category"]})

        # 5. Save the planned cards before the first one is sent (contract rule 4).
        record.save_planned(review_id, review["row"], planned)
        saved = record.get(review_id)
    else:
        # An earlier run stopped halfway. Send only the missing cards, from the saved
        # plan, without asking the LLM again (contract rule 3).
        entry_log["message"] = "continued from an earlier run"

    # 6. Send the cards that are not delivered yet.
    for planned_card in saved["cards"]:
        if planned_card["status"] in ("DELIVERED", "DELIVERY_REJECTED"):
            continue  # delivered: keep it. Rejected: a person must check it, do not retry.

        if planned_card["status"] == "DELIVERY_UNKNOWN":
            # The card may exist already. Search the board before sending again.
            found_status, found = sender.find_card(planned_card["delivery_key"])
            if found_status is None:
                answer = {"status": "DELIVERY_UNKNOWN", "card_id": None, "message": "the board could not be searched, nothing sent"}
            elif found is not None:
                answer = {"status": "DELIVERED", "card_id": found["id"], "message": "found on the board, not sent again"}
            else:
                answer = send_card(planned_card["card"], sender, list(list_ids.values()), wait_seconds=wait_seconds)
        else:
            answer = send_card(planned_card["card"], sender, list(list_ids.values()), wait_seconds=wait_seconds)

        record.save_card_result(review_id, planned_card["delivery_key"], answer["status"], answer["card_id"])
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


def run(input_path, live, limit=None, approval_path="data/approval.csv", llm=None, sender=None, wait_seconds=2,
        record=None, record_path="data/delivery_record.json"):
    """Run the flow on a file. Returns (log entries, input_problems)."""
    accepted, problems = load_reviews(input_path)
    if limit is not None:
        accepted = accepted[:limit]

    if live:
        settings = load_trello_settings()
        list_ids = settings["list_ids"]
        llm = llm or OpenAILLM()
        sender = sender or RealTrello(settings["TRELLO_API_KEY"], settings["TRELLO_TOKEN"], settings["TRELLO_BOARD_ID"])
        approved_ids = load_approvals(approval_path)
        record = record or DeliveryRecord(record_path)
    else:
        list_ids = fake_list_ids()
        llm = llm or FakeLLM()
        sender = sender or FakeTrello()
        approved_ids = None  # a dry run sends nothing anywhere, so no approval is needed
        record = record or DeliveryRecord()  # in memory only: a dry run never touches the real record

    entries = []
    for review in accepted:
        entry = process_review(review, llm, sender, list_ids, approved_ids, wait_seconds, record)
        entries.append(entry)
        # A refused key would fail for every review: stop the run.
        if any(card["status"] == "DELIVERY_AUTH" for card in entry["cards"]):
            break
    return entries, problems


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
    args = parser.parse_args()

    if args.dry_run and args.test_board:
        raise SystemExit("Choose either --dry-run or --test-board, not both.")
    live = args.test_board  # without --test-board, it is always a dry run

    records, problems = run(args.input, live, args.limit, args.approval)
    print_summary(records, problems, live)
    print("Log saved       :", save_log(records, problems, live))
