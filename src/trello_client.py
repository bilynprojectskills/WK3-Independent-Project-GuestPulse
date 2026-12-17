"""Send cards to Trello, or to a fake Trello for tests.

The rules come from contracts.md, section 3 (Output contract).
A card is checked before it is sent. Python never reports a card as
delivered without a card ID from Trello.
"""

import argparse
import json
import os
import time
from datetime import datetime

import requests
from dotenv import load_dotenv

from src.output_validation import CHECKLIST_ITEMS, CHECKLIST_NAME, PRIORITY_LABELS, all_labels, due_date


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


def check_card(card, allowed_list_ids, allowed_label_ids=None):
    """Check a card against the output contract. Returns a list of problems (empty = OK).

    allowed_label_ids: the label IDs on the test board. None skips that one check.
    """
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

    # The due date must be a real date and time in Trello's format.
    due = card.get("due")
    try:
        datetime.strptime(due, "%Y-%m-%dT%H:%M:%S.000Z")
    except (TypeError, ValueError):
        problems.append("due is missing or not a date")

    # Two labels: the priority and the category.
    labels = card.get("idLabels")
    if not isinstance(labels, list) or len(labels) != 2:
        problems.append("idLabels must hold 2 labels")
    elif allowed_label_ids is not None:
        for label_id in labels:
            if label_id not in allowed_label_ids:
                problems.append("a label is not on the test board")

    # Extra fields are not allowed: we send exactly what the contract describes.
    for field in card:
        if field not in ["idList", "name", "desc", "due", "idLabels"]:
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


def send_card(card, sender, allowed_list_ids, wait_seconds=2, allowed_label_ids=None):
    """Check the card, send it with the sender, and explain what happened.

    sender is FakeTrello (for tests) or RealTrello (the test board).
    Both have the same create_card() method, so this function works with either.
    """
    problems = check_card(card, allowed_list_ids, allowed_label_ids)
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
        self.checklists = {}  # card ID -> checklist items
        self.attachments = {}  # card ID -> IDs of the cards linked to it
        self.comments = {}  # card ID -> comments
        self.checklist_fails = fail_with == "checklist"
        self.links_fail = fail_with == "links"
        self.labels = fake_label_ids()

    def create_card(self, card):
        self.calls = self.calls + 1

        failing = self.fail_with is not None and self.fail_with not in ("checklist", "links")
        if self.fail_times is not None and self.calls > self.fail_times:
            failing = False

        if failing:
            if self.fail_with == "timeout_after_create":
                self.cards.append(stored_copy(card, format(len(self.cards) + 1, "024x")))
                return None, None
            if self.fail_with == "timeout":
                return None, None
            if self.fail_with == "no_id":
                return 200, {"idList": card["idList"]}
            return self.fail_with, None

        # Make an ID that looks like Trello's: 24 characters, 0-9 and a-f.
        card_id = format(len(self.cards) + 1, "024x")
        self.cards.append(stored_copy(card, card_id))
        return 200, {"id": card_id, "idList": card["idList"]}

    def find_card(self, delivery_key):
        """Same as RealTrello.find_card: (200, card or None)."""
        return 200, find_in_cards(self.cards, delivery_key)

    def get_labels(self):
        """Same as RealTrello.get_labels: (200, {label name: label ID})."""
        return 200, dict(self.labels)

    def add_checklist(self, card_id, items=CHECKLIST_ITEMS):
        """Same as RealTrello.add_checklist: True when the checklist was added."""
        if self.checklist_fails:
            return False
        self.checklists[card_id] = list(items)
        return True

    def link_cards(self, lookup_card_id, team_card_ids, comment):
        """Same as RealTrello.link_cards: True when every link and comment was added."""
        if self.links_fail:
            return False
        for team_card_id in team_card_ids:
            self.attachments.setdefault(team_card_id, []).append(lookup_card_id)
            self.attachments.setdefault(lookup_card_id, []).append(team_card_id)
            self.comments.setdefault(team_card_id, []).append(comment)
        return True


def stored_copy(card, card_id):
    """What the fake board keeps: the card with its new ID."""
    copy = dict(card)
    copy["id"] = card_id
    return copy


def fake_label_ids():
    """Made-up label IDs for dry runs and tests, one per label."""
    ids = {}
    number = 1
    for name in all_labels():
        ids[name] = format(1000 + number, "024x")
        number = number + 1
    return ids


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

    def get_labels(self):
        """Read the labels of the test board. Returns (200, {label name: label ID}) or (None, None)."""
        try:
            response = requests.get(
                "https://api.trello.com/1/boards/" + self.board_id + "/labels",
                headers=self.headers,
                params={"fields": "id,name", "limit": 1000},
                timeout=self.timeout_seconds,
            )
            if response.status_code != 200:
                return None, None
            labels = {}
            for label in response.json():
                if label.get("name"):  # Trello's default labels have no name: skip them
                    labels[label["name"]] = label["id"]
            return 200, labels
        except (requests.RequestException, ValueError):
            return None, None

    def create_label(self, name, color):
        """Create one label on the test board. Returns True when Trello confirms it."""
        try:
            # The board's address works with the short board ID from .env (the idBoard field does not).
            response = requests.post(
                "https://api.trello.com/1/boards/" + self.board_id + "/labels",
                headers=self.headers,
                json={"name": name, "color": color},
                timeout=self.timeout_seconds,
            )
            return response.status_code == 200
        except requests.RequestException:
            return False

    def add_checklist(self, card_id, items=CHECKLIST_ITEMS):
        """Add the "Next steps" checklist to a card. Returns True when every item was added."""
        try:
            response = requests.post(
                "https://api.trello.com/1/checklists",
                headers=self.headers,
                json={"idCard": card_id, "name": CHECKLIST_NAME},
                timeout=self.timeout_seconds,
            )
            if response.status_code != 200:
                return False
            checklist_id = response.json()["id"]
            for item in items:
                response = requests.post(
                    "https://api.trello.com/1/checklists/" + checklist_id + "/checkItems",
                    headers=self.headers,
                    json={"name": item},
                    timeout=self.timeout_seconds,
                )
                if response.status_code != 200:
                    return False
            return True
        except (requests.RequestException, ValueError, KeyError):
            return False


    def card_url(self, card_id):
        """The card's web address, or None."""
        try:
            response = requests.get(
                "https://api.trello.com/1/cards/" + card_id,
                headers=self.headers,
                params={"fields": "shortUrl"},
                timeout=self.timeout_seconds,
            )
            if response.status_code != 200:
                return None
            return response.json().get("shortUrl")
        except (requests.RequestException, ValueError):
            return None

    def post_ok(self, address, body):
        """Send one POST to Trello. True when Trello answers 200."""
        try:
            response = requests.post(address, headers=self.headers, json=body, timeout=self.timeout_seconds)
            return response.status_code == 200
        except requests.RequestException:
            return False

    def link_cards(self, lookup_card_id, team_card_ids, comment):
        """Link the "Find the room" card and each team card both ways, then comment on each team card.

        Trello shows a link to another card as a small card preview, so people move between
        the two cards with one click. Returns True when every step worked.
        """
        lookup_url = self.card_url(lookup_card_id)
        if lookup_url is None:
            return False
        for team_card_id in team_card_ids:
            team_url = self.card_url(team_card_id)
            if team_url is None:
                return False
            base = "https://api.trello.com/1/cards/"
            if not self.post_ok(base + team_card_id + "/attachments", {"url": lookup_url, "name": "Find the room (Management)"}):
                return False
            if not self.post_ok(base + lookup_card_id + "/attachments", {"url": team_url, "name": "Team card"}):
                return False
            if not self.post_ok(base + team_card_id + "/actions/comments", {"text": comment}):
                return False
        return True


def setup_labels(trello):
    """Create the labels GuestPulse needs on the test board. Labels that already exist are kept.

    Returns the names of the labels that were created.
    """
    status, existing = trello.get_labels()
    if status is None:
        raise SystemExit("Could not read the labels of the test board.")
    created = []
    for name, color in all_labels().items():
        if name not in existing:
            if not trello.create_label(name, color):
                raise SystemExit("Trello did not create the label " + name)
            created.append(name)
    return created


def make_test_card(list_id, label_ids):
    """A made-up card for checking the connection. It contains no real review."""
    return {
        "idList": list_id,
        "name": "[DEMO][High] Investigate: security",
        "desc": "TEST CARD, made-up data, not a real review.\n"
        "Purpose: check that GuestPulse can create a card on the test board.\n"
        "Delivery key: day2-test:security",
        "due": due_date("High"),
        "idLabels": [label_ids[PRIORITY_LABELS["High"][0]], label_ids["security"]],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Trello connection check for GuestPulse.")
    parser.add_argument("--test-card", action="store_true", help="send one made-up card to the Security list")
    parser.add_argument("--setup-labels", action="store_true", help="create the priority and category labels on the test board (once)")
    args = parser.parse_args()

    if args.setup_labels:
        settings = load_trello_settings()
        trello = RealTrello(settings["TRELLO_API_KEY"], settings["TRELLO_TOKEN"], settings["TRELLO_BOARD_ID"])
        created = setup_labels(trello)
        print("Labels created:", len(created), "of", len(all_labels()))
        for name in created:
            print("  " + name)
    elif not args.test_card:
        parser.print_help()
    else:
        settings = load_trello_settings()
        trello = RealTrello(settings["TRELLO_API_KEY"], settings["TRELLO_TOKEN"], settings["TRELLO_BOARD_ID"])
        allowed = list(settings["list_ids"].values())
        status, label_ids = trello.get_labels()
        if status is None or PRIORITY_LABELS["High"][0] not in label_ids or "security" not in label_ids:
            raise SystemExit("Labels missing on the test board. Run: python -m src.trello_client --setup-labels")
        card = make_test_card(settings["list_ids"]["Security"], label_ids)
        # The test card is not kept in the delivery record, so running this again creates another test card.
        answer = send_card(card, trello, allowed)
        print("Status :", answer["status"])
        print("Card ID:", answer["card_id"])
        print("Message:", answer["message"])

