"""Check the LLM answer, then turn it into Trello cards.

The rules come from contracts.md:
- "2. LLM contract", "Rejection rules": checking the LLM answer
- "Categories and routing": which list and priority each category gets
- "3. Output contract": what a card looks like

The LLM only chooses the category and copies the guest's words.
Python chooses the list, the priority, the title and the description.
"""

import json
from datetime import date, timedelta

from src.room_details import find_room, room_lines


# The routing table from contracts.md: category -> (Trello list, priority).
ROUTING = {
    "security": ("Security", "High"),
    "climate": ("Maintenance", "High"),
    "plumbing": ("Maintenance", "High"),
    "cleanliness": ("Housekeeping", "Medium"),
    "check_in": ("Reception", "Medium"),
    "noise": ("Reception", "Medium"),
    "breakfast": ("Food and Beverage", "Medium"),
    "billing": ("Management", "Medium"),
    "staff_service": ("Management", "Medium"),
    "room_condition": ("Maintenance", "Medium"),
    "wifi_tv": ("Maintenance", "Medium"),
    "room_size": ("Management", "Low"),
    "other": ("Manual Review", "Review"),
}

CATEGORIES = list(ROUTING.keys())

# How many days the team has, by priority (decisions.md, 17 December 2026).
DUE_DAYS = {"High": 1, "Medium": 3, "Low": 7, "Review": 2}

# Labels on the board. A priority label (coloured) and a category label on every card,
# so each team can filter the board by what is urgent and by kind of problem.
PRIORITY_LABELS = {
    "High": ("Priority: High", "red"),
    "Medium": ("Priority: Medium", "orange"),
    "Low": ("Priority: Low", "green"),
    "Review": ("Priority: Review", "purple"),
}
CATEGORY_LABEL_COLOR = "sky"

# Problems that happen in a guest room. If the room is not known, Management gets a
# "Find the room" card (decisions.md, 17 December 2026). room_size is left out: it goes
# to Management already, and nobody has to go to the room to fix it.
ROOM_CATEGORIES = ["security", "climate", "plumbing", "cleanliness", "noise", "room_condition", "wifi_tv"]
ROOM_LOOKUP = "room_lookup"  # the last part of the delivery key of a "Find the room" card
ROOM_UNKNOWN_LABEL = ("Room unknown", "yellow")


def all_labels():
    """Every label the board needs: {label name: colour}. 4 priority + 13 category labels."""
    labels = {}
    for name, color in PRIORITY_LABELS.values():
        labels[name] = color
    for category in CATEGORIES:
        labels[category] = CATEGORY_LABEL_COLOR
    labels[ROOM_UNKNOWN_LABEL[0]] = ROOM_UNKNOWN_LABEL[1]
    return labels


# The same next steps on every card, added as a Trello checklist.
CHECKLIST_NAME = "Next steps"
CHECKLIST_ITEMS = [
    "Check whether the problem still exists",
    "Fix it, or plan the fix",
    "Write a comment on what was done, then move the card to Done",
]
ROOM_LOOKUP_ITEMS = [
    "Find the booking: review date, room type and length of stay are on this card",
    "Write the room number as a comment on the team cards",
    "Move this card to Done",
]


# GuestPulse's first comment on a team card whose room is not known. The whole conversation
# between the team and Management then happens in that one card.
ROOM_COMMENT = (
    "GuestPulse: the room is not known. Management has been asked to find it (see the linked card "
    "\"Find the room\"). Management: please write the room number as a comment on this card, "
    "so the team sees it here."
)


def checklist_items(category):
    """The checklist for a card: the room lookup has its own steps."""
    if category == ROOM_LOOKUP:
        return ROOM_LOOKUP_ITEMS
    return CHECKLIST_ITEMS

MAX_EVIDENCE_LENGTH = 180


def llm_error(code, message):
    """The answer for a rejected LLM response. No cards are made."""
    return {"status": code, "issues": [], "message": message}


def check_llm_answer(answer_text, sent_texts):
    """Check the raw LLM answer against the LLM contract.

    answer_text: the text the LLM returned.
    sent_texts: the two cleaned texts that were sent (the evidence must come from them).

    Returns {"status": "OK" or "NO_ACTION" or an error code, "issues": [...], "message": "..."}.
    If one complaint fails a check, the whole answer is rejected.
    A repeated category is merged into one complaint that keeps every quote
    (decisions.md, 16 and 17 December 2026).
    """
    # 1. It must be valid JSON.
    try:
        answer = json.loads(answer_text)
    except (json.JSONDecodeError, TypeError):
        return llm_error("LLM_JSON", "the answer is not valid JSON")

    # 2. It must be one object with exactly one field: issues (a list).
    if not isinstance(answer, dict):
        return llm_error("LLM_SCHEMA", "the answer must be a JSON object")
    if "issues" not in answer:
        return llm_error("LLM_SCHEMA", "issues is missing")
    for key in answer:
        if key != "issues":
            return llm_error("LLM_SCHEMA", "unexpected field " + key)
    if not isinstance(answer["issues"], list):
        return llm_error("LLM_SCHEMA", "issues must be a list")

    # 3. Check every complaint.
    seen_categories = []
    for issue in answer["issues"]:
        if not isinstance(issue, dict):
            return llm_error("LLM_SCHEMA", "each issue must be an object")
        for key in issue:
            if key not in ["category", "evidence"]:
                return llm_error("LLM_SCHEMA", "unexpected field " + key)

        category = issue.get("category")
        evidence = issue.get("evidence")

        if not isinstance(category, str) or category.strip() == "":
            return llm_error("LLM_SCHEMA", "category is missing or empty")
        if category not in CATEGORIES:
            return llm_error("LLM_SCHEMA", 'category "' + category + '" is not allowed')
        if not isinstance(evidence, str) or evidence.strip() == "":
            return llm_error("LLM_SCHEMA", 'evidence is missing for category "' + category + '"')
        if len(evidence) > MAX_EVIDENCE_LENGTH:
            return llm_error("LLM_SCHEMA", 'evidence is longer than 180 characters for category "' + category + '"')

        # The quote must appear word for word in one of the two texts that were sent.
        found = False
        for text in sent_texts:
            if evidence in text:
                found = True
        if not found:
            return llm_error("LLM_EVIDENCE", 'the evidence for "' + category + '" is not in the review')

        seen_categories.append(category)

    if len(answer["issues"]) == 0:
        return {"status": "NO_ACTION", "issues": [], "message": "no complaint found"}

    # 4. One category becomes one card. If the LLM repeated a category, merge the repeat
    # into the first one and keep its quote too, so the team sees all the guest's words.
    # Every repeat was fully checked above, so an invented quote still rejects the whole answer.
    issues = []
    kept = {}  # category -> the merged complaint in issues
    for issue in answer["issues"]:
        category = issue["category"]
        if category not in kept:
            merged_issue = {"category": category, "evidence": issue["evidence"]}
            issues.append(merged_issue)
            kept[category] = merged_issue
        else:
            first = kept[category]
            quotes_so_far = [first["evidence"]] + first.get("more_evidence", [])
            if issue["evidence"] not in quotes_so_far:
                # Python adds this field. It is not part of the LLM answer.
                first.setdefault("more_evidence", []).append(issue["evidence"])
    message = str(len(issues)) + " complaint(s)"
    merged = len(answer["issues"]) - len(issues)
    if merged > 0:
        message = message + ", " + str(merged) + " repeated category merged"
    return {"status": "OK", "issues": issues, "message": message}


def due_date(priority, today=None):
    """The due date for a card: today plus the days for its priority, at 17:00 (UTC, London time in winter)."""
    if today is None:
        today = date.today()
    due_day = today + timedelta(days=DUE_DAYS[priority])
    return due_day.isoformat() + "T17:00:00.000Z"


def build_card(review, issue, list_ids, label_ids, today=None, booking_rooms=None):
    """Turn one checked complaint into a Trello card.

    review: an accepted review from input_validation (gives the date and review_id).
    issue: {"category": ..., "evidence": ...} after check_llm_answer.
        It may also have "more_evidence": extra quotes from a repeated category.
    list_ids: list name -> Trello list ID, from TRELLO_LIST_IDS_JSON.
    label_ids: label name -> Trello label ID, read from the board.
    today: the day the card is planned (tests give a fixed day).
    booking_rooms: reservation ID -> room number, from the booking system (optional).
    """
    category = issue["category"]
    list_name, priority = ROUTING[category]
    delivery_key = review["review_id"] + ":" + category
    due = due_date(priority, today)
    priority_label = PRIORITY_LABELS[priority][0]

    description = (
        "Team: " + list_name + "\n"
        "Priority: " + priority + " (due " + due[:10] + ")\n"
    )
    for line in room_lines(review, booking_rooms):
        description = description + line + "\n"
    description = (
        description
        + "Review date: " + review["review_date"] + "\n"
        "Category: " + category + "\n"
        'Guest wrote: "' + issue["evidence"] + '"\n'
    )
    for quote in issue.get("more_evidence", []):
        description = description + 'Guest also wrote: "' + quote + '"\n'
    description = description + "Historical review. Check whether the problem still exists.\n"
    description = description + "Delivery key: " + delivery_key
    card = {
        "idList": list_ids[list_name],
        "name": "[DEMO][" + priority + "] Investigate: " + category,
        "desc": description,
        "due": due,
        "idLabels": [label_ids[priority_label], label_ids[category]],
    }
    return card, delivery_key, list_name


def build_room_lookup_card(review, issues, list_ids, label_ids, today=None, booking_rooms=None):
    """A "Find the room" card for Management, or None when it is not needed.

    It is needed when a complaint happened in a guest room and nobody knows the room.
    The team cards are still sent at once, so the team can start while Management
    finds the room.
    """
    if find_room(review, booking_rooms) is not None:
        return None
    room_issues = [issue for issue in issues if issue["category"] in ROOM_CATEGORIES]
    if len(room_issues) == 0:
        return None

    # The most urgent room complaint sets the priority, so a High problem is found fast.
    priority = "Low"
    for order in ["Medium", "High"]:
        for issue in room_issues:
            if ROUTING[issue["category"]][1] == order:
                priority = order
    due = due_date(priority, today)
    delivery_key = review["review_id"] + ":" + ROOM_LOOKUP

    description = (
        "Team: Management\n"
        "Priority: " + priority + " (due " + due[:10] + ")\n"
        "Task: find the room for this review, using the guest's name and stay below. Write it as a comment on the linked team card, so the team sees it there.\n"
    )
    for issue in room_issues:
        list_name, issue_priority = ROUTING[issue["category"]]
        description = description + "Team card: " + list_name + ", [DEMO][" + issue_priority + "] Investigate: " + issue["category"] + "\n"
    for line in room_lines(review, booking_rooms):
        description = description + line + "\n"
    description = description + "Review date: " + review["review_date"] + "\n"
    description = description + "Historical review. Check whether the problem still exists.\n"
    description = description + "Delivery key: " + delivery_key

    card = {
        "idList": list_ids["Management"],
        "name": "[DEMO][" + priority + "] Find the room: " + ", ".join(issue["category"] for issue in room_issues),
        "desc": description,
        "due": due,
        "idLabels": [label_ids[PRIORITY_LABELS[priority][0]], label_ids[ROOM_UNKNOWN_LABEL[0]]],
    }
    return card, delivery_key, "Management"

