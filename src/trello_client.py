"""Send cards to Trello, or to a fake Trello for tests.

The rules come from contracts.md, section 3 (Output contract).
A card is checked before it is sent. Python never reports a card as
delivered without a card ID from Trello.
"""

import argparse
import json
import os
import time

import requests
from dotenv import load_dotenv


ALLOWED_PRIORITIES = ["High", "Medium", "Low", "Review"]

# Trello says "too many requests" (429): wait and try again, at most this many times.
MAX_RETRIES = 3


def find_priority(name):
    """Read the priority from a title like "[DEMO][High] Investigate: climate"."""
    start = "[DEMO]["
    if not name.startswith(start):
        return None
    end = name.find("]", len(start))
    if end == -1:
        return None
    return name[len(start):end]


def check_card(card, allowed_list_ids):
    """Check a card against the output contract. Returns a list of problems (empty = OK)."""
    problems = []

    # The three required fields must be non-empty text.
    for field in ["idList", "name", "desc"]:
        value = card.get(field)
        if not isinstance(value, str) or value.strip() == "":
            problems.append(field + " is empty")

    # Only the approved test lists may receive cards.
    if card.get("idList") and card["idList"] not in allowed_list_ids:
        problems.append("idList is not one of the approved lists")

    # The title must follow the format and use an allowed priority.
    name = card.get("name") or ""
    if name:
        priority = find_priority(name)
        if priority is None:
            problems.append('name must start with "[DEMO][priority]"')
        elif priority not in ALLOWED_PRIORITIES:
            problems.append('priority "' + priority + '" is not allowed')

    # The description must carry the delivery key, so the card links back to its review.
    desc = card.get("desc") or ""
    if desc and "Delivery key: " not in desc:
        problems.append("desc has no delivery key")

    # Extra fields are not allowed: we send exactly what the contract describes.
    for field in card:
        if field not in ["idList", "name", "desc"]:
            problems.append("unexpected field " + field)

    return problems


def result(status, message, card_id=None):
    """The answer of send_card. It never contains keys or tokens."""
    return {"status": status, "card_id": card_id, "message": message}


def find_in_cards(cards, delivery_key):
    """Find the card whose description holds exactly this delivery key. Returns the card or None."""
    wanted = "Delivery key: " + delivery_key
    for card in cards:
        for line in (card.get("desc") or "").splitlines():
            if line.strip() == wanted:
                return card
    return None


def send_card(card, sender, allowed_list_ids, wait_seconds=2):
    """Check the card, send it with the sender, and explain what happened.

    sender is FakeTrello (for tests) or RealTrello (the test board).
    Both have the same create_card() method, so this function works with either.
    """
    problems = check_card(card, allowed_list_ids)
    if len(problems) > 0:
        # An invalid card is never sent.
        return result("OUTPUT_INVALID", ", ".join(problems))

    retries = 0
    while True:
        status_code, data = sender.create_card(card)

        # No answer at all: timeout or lost connection. The card may exist anyway.
        if status_code is None:
            return result("DELIVERY_UNKNOWN", "no answer from Trello. Search the board for the delivery key before sending again.")

        # Key or token refused: every other card would fail too, so the run must stop.
        if status_code in (401, 403):
            return result("DELIVERY_AUTH", "Trello refused the key or token (" + str(status_code) + ")")

        # Too many requests: wait a little longer each time, then try again.
        if status_code == 429:
            if retries >= MAX_RETRIES:
                return result("DELIVERY_RETRY", "Trello still says too many requests after " + str(MAX_RETRIES) + " retries")
            retries = retries + 1
            time.sleep(wait_seconds * retries)
            continue

        # Trello's own server failed. Like a timeout, the card may or may not exist.
        if status_code >= 500:
            return result("DELIVERY_UNKNOWN", "Trello server error (" + str(status_code) + "). Search the board before sending again.")

        # Trello refused this card (400, 404 and other 4xx). Retrying would not help.
        if status_code >= 400:
            return result("DELIVERY_REJECTED", "Trello refused the card (" + str(status_code) + "). A person should check it.")

        # Success is only real when Trello returns a card ID on the list we asked for.
        if not data or not data.get("id"):
            return result("DELIVERY_UNKNOWN", "Trello answered without a card ID")
        if data.get("idList") != card["idList"]:
            return result("DELIVERY_UNKNOWN", "Trello put the card on a different list")

        return result("DELIVERED", "card created", card_id=data["id"])


class FakeTrello:
    """A pretend Trello for tests. It makes no internet calls.

    fail_with can be 401, 400, 429, 500, "timeout" or "no_id" to act out a failure.
    "timeout_after_create" creates the card but gives no answer, like a real timeout
    where the card exists anyway.
    fail_times limits how often it fails (for example 429 once, then success).
    """

    def __init__(self, fail_with=None, fail_times=None):
        self.fail_with = fail_with
        self.fail_times = fail_times
        self.calls = 0
        self.cards = []  # the cards it "created", so tests can count them

    def create_card(self, card):
        self.calls = self.calls + 1

        failing = self.fail_with is not None
        if self.fail_times is not None and self.calls > self.fail_times:
            failing = False

        if failing:
            if self.fail_with == "timeout_after_create":
                self.cards.append({"id": format(len(self.cards) + 1, "024x"), "idList": card["idList"], "name": card["name"], "desc": card["desc"]})
                return None, None
            if self.fail_with == "timeout":
                return None, None
            if self.fail_with == "no_id":
                return 200, {"idList": card["idList"]}
            return self.fail_with, None

        # Make an ID that looks like Trello's: 24 characters, 0-9 and a-f.
        card_id = format(len(self.cards) + 1, "024x")
        self.cards.append({"id": card_id, "idList": card["idList"], "name": card["name"], "desc": card["desc"]})
        return 200, {"id": card_id, "idList": card["idList"]}

    def find_card(self, delivery_key):
        """Same as RealTrello.find_card: (200, card or None)."""
        return 200, find_in_cards(self.cards, delivery_key)


# The seven lists from the routing table in contracts.md.
LIST_NAMES = ["Security", "Maintenance", "Housekeeping", "Reception", "Food and Beverage", "Management", "Manual Review"]


def load_trello_settings():
    """Read the Trello values from .env. Stop with a clear message if one is missing.

    The message names the missing variable, never a value.
    """
    load_dotenv()
    settings = {}
    for name in ["TRELLO_API_KEY", "TRELLO_TOKEN", "TRELLO_BOARD_ID", "TRELLO_LIST_IDS_JSON"]:
        value = (os.getenv(name) or "").strip()
        if value == "":
            raise SystemExit("Missing value in .env: " + name)
        settings[name] = value

    try:
        list_ids = json.loads(settings["TRELLO_LIST_IDS_JSON"])
    except json.JSONDecodeError:
        raise SystemExit("TRELLO_LIST_IDS_JSON in .env is not valid JSON")
    for name in LIST_NAMES:
        if name not in list_ids:
            raise SystemExit("TRELLO_LIST_IDS_JSON in .env has no ID for the list " + name)
    settings["list_ids"] = list_ids
    return settings


class RealTrello:
    """Sends cards to the real Trello test board.

    It has the same create_card() method as FakeTrello, so send_card() works with both.
    """

    def __init__(self, api_key, token, board_id=None, timeout_seconds=15):
        # The key and token go in a header. They never appear in the web address or in logs.
        self.headers = {"Authorization": 'OAuth oauth_consumer_key="' + api_key + '", oauth_token="' + token + '"'}
        self.board_id = board_id
        self.timeout_seconds = timeout_seconds

    def create_card(self, card):
        try:
            response = requests.post(
                "https://api.trello.com/1/cards",
                headers=self.headers,
                json=card,
                timeout=self.timeout_seconds,
            )
        except requests.RequestException:
            # Timeout or lost connection: we do not know if the card was created.
            return None, None

        if response.status_code != 200:
            return response.status_code, None
        try:
            return 200, response.json()
        except ValueError:
            # Trello said OK but the answer was unreadable: send_card treats this as unknown.
            return 200, None

    def find_card(self, delivery_key):
        """Look for a card with this delivery key on the test board.

        Used after a timeout, when a card may exist even though Trello did not answer.
        Returns (200, card or None) when the board was read, or (None, None) when it could not be read.
        """
        try:
            response = requests.get(
                "https://api.trello.com/1/boards/" + self.board_id + "/cards",
                headers=self.headers,
                params={"fields": "id,idList,desc"},
                timeout=self.timeout_seconds,
            )
        except requests.RequestException:
            return None, None
        if response.status_code != 200:
            return None, None
        try:
            cards = response.json()
        except ValueError:
            return None, None
        return 200, find_in_cards(cards, delivery_key)


def make_test_card(list_id):
    """A made-up card for checking the connection. It contains no real review."""
    return {
        "idList": list_id,
        "name": "[DEMO][High] Investigate: security",
        "desc": "TEST CARD, made-up data, not a real review.\n"
        "Purpose: check that GuestPulse can create a card on the test board.\n"
        "Delivery key: day2-test:security",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Trello connection check for GuestPulse.")
    parser.add_argument("--test-card", action="store_true", help="send one made-up card to the Security list")
    args = parser.parse_args()

    if not args.test_card:
        parser.print_help()
    else:
        settings = load_trello_settings()
        trello = RealTrello(settings["TRELLO_API_KEY"], settings["TRELLO_TOKEN"])
        allowed = list(settings["list_ids"].values())
        card = make_test_card(settings["list_ids"]["Security"])
        # The test card is not kept in the delivery record, so running this again creates another test card.
        answer = send_card(card, trello, allowed)
        print("Status :", answer["status"])
        print("Card ID:", answer["card_id"])
        print("Message:", answer["message"])

