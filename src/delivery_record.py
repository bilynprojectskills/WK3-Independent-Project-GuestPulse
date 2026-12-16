"""The delivery record: what GuestPulse already did with each review.

The rules come from contracts.md, section 3 (Duplicates).
For every review it saves the planned cards and, for each card, the status,
the Trello card ID and the time. Before a review goes to the LLM, Python looks
here first, so a second run of the same reviews creates no new cards.

Live runs keep the record in data/delivery_record.json (private, ignored by git),
because the planned cards contain the guest's words.
Dry runs and tests keep it in memory only, so they never touch the real record.
"""

import json
import os
from datetime import datetime


class DeliveryRecord:
    def __init__(self, path=None):
        """path=None keeps the record in memory only (dry runs and tests)."""
        self.path = path
        self.reviews = {}
        if path is not None and os.path.exists(path):
            with open(path, encoding="utf-8") as file:
                self.reviews = json.load(file)

    def get(self, review_id):
        """The saved entry for a review, or None if it was never processed."""
        return self.reviews.get(review_id)

    def save_no_action(self, review_id, row):
        """The LLM found no complaint. Saved so the review is not sent to the LLM again."""
        self.reviews[review_id] = {"row": row, "no_action": True, "cards": [], "time": now()}
        self.write()

    def save_planned(self, review_id, row, planned):
        """Save all cards of a review before the first one is sent (contract rule 4).

        If the run stops halfway, the next run sends the missing cards from here,
        without asking the LLM again (contract rule 3).
        """
        cards = []
        for item in planned:
            cards.append(
                {
                    "delivery_key": item["delivery_key"],
                    "category": item["category"],
                    "list": item["list"],
                    "card": item["card"],
                    "status": "PLANNED",
                    "card_id": None,
                    "time": now(),
                }
            )
        self.reviews[review_id] = {"row": row, "no_action": False, "cards": cards, "time": now()}
        self.write()

    def save_card_result(self, review_id, delivery_key, status, card_id):
        """Save what happened to one card, straight after it happened."""
        for card in self.reviews[review_id]["cards"]:
            if card["delivery_key"] == delivery_key:
                card["status"] = status
                card["card_id"] = card_id
                card["time"] = now()
        self.write()

    def write(self):
        """Save to the file. Write a temporary file first, so a crash cannot leave half a file."""
        if self.path is None:
            return
        folder = os.path.dirname(self.path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        temporary = self.path + ".tmp"
        with open(temporary, "w", encoding="utf-8") as file:
            json.dump(self.reviews, file, indent=2, ensure_ascii=False)
        os.replace(temporary, self.path)


def is_finished(entry):
    """A review is finished when the LLM found nothing, or every card was delivered."""
    if entry["no_action"]:
        return True
    for card in entry["cards"]:
        if card["status"] != "DELIVERED":
            return False
    return True


def now():
    return datetime.now().isoformat(timespec="seconds")
