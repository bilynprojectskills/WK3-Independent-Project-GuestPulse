"""Check the LLM answer, then turn it into Trello cards.

The rules come from contracts.md:
- "2. LLM contract", "Rejection rules": checking the LLM answer
- "Categories and routing": which list and priority each category gets
- "3. Output contract": what a card looks like

The LLM only chooses the category and copies the guest's words.
Python chooses the list, the priority, the title and the description.
"""

import json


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
    A repeated category is merged: the first one is kept (decisions.md, 16 December 2026).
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

    # 4. One category becomes one card. If the LLM repeated a category, keep the first one.
    # Every repeat was fully checked above, so an invented quote still rejects the whole answer.
    issues = []
    kept = []
    for issue in answer["issues"]:
        if issue["category"] not in kept:
            issues.append(issue)
            kept.append(issue["category"])
    message = str(len(issues)) + " complaint(s)"
    merged = len(answer["issues"]) - len(issues)
    if merged > 0:
        message = message + ", " + str(merged) + " repeated category merged"
    return {"status": "OK", "issues": issues, "message": message}


def build_card(review, issue, list_ids):
    """Turn one checked complaint into a Trello card.

    review: an accepted review from input_validation (gives the date and review_id).
    issue: {"category": ..., "evidence": ...} after check_llm_answer.
    list_ids: list name -> Trello list ID, from TRELLO_LIST_IDS_JSON.
    """
    category = issue["category"]
    list_name, priority = ROUTING[category]
    delivery_key = review["review_id"] + ":" + category

    description = (
        "Review date: " + review["review_date"] + "\n"
        "Category: " + category + "\n"
        'Guest wrote: "' + issue["evidence"] + '"\n'
        "Historical review. Check whether the problem still exists.\n"
        "Delivery key: " + delivery_key
    )
    card = {
        "idList": list_ids[list_name],
        "name": "[DEMO][" + priority + "] Investigate: " + category,
        "desc": description,
    }
    return card, delivery_key, list_name
