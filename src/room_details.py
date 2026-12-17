"""Guest and room details for a card: who, which room, what kind of room, what kind of stay.

Python finds these facts. The LLM never sees them: only the two cleaned review texts are
sent, and privacy cleaning still removes room numbers. They go only to the cards on the
internal Trello board, so the team knows who and where (decisions.md, 17 December 2026).

Where the guest's name comes from, best source first:
1. The hotel's booking system: the review's reservation ID gives the name.
2. The review file's optional Guest_Name column.
3. Otherwise the card says "Guest: not known".

Where the room number comes from, best source first:
1. The hotel's booking system: the review's reservation ID gives the room.
   The public Kaggle data has no reservation IDs, so this is shown with made-up data.
2. The guest's own words, for example "room 412 had no hot water".
3. Otherwise the card says "Room: not known".
"""

import csv
import re

from src.privacy import ROOM_PATTERN

# A tag is a room type when it has one of these words, for example "Deluxe Double Room".
ROOM_WORDS = ["Room", "Suite", "Studio"]


def read_tags(tags_text):
    """Turn the Kaggle Tags text "[' Leisure trip ', ' Deluxe Double Room ']" into a list of tags."""
    tags = []
    for part in (tags_text or "").strip().strip("[]").split(","):
        tag = part.strip().strip("'\"").strip()
        if tag != "":
            tags.append(tag)
    return tags


def find_room_type(tags):
    """The first tag that names a room type, or None."""
    for tag in tags:
        for word in ROOM_WORDS:
            if word in tag:
                return tag
    return None


def find_stay(tags):
    """The length of stay and kind of trip, for example "Stayed 2 nights, Leisure trip", or None."""
    parts = []
    for tag in tags:
        if tag.startswith("Stayed") or tag.endswith("trip"):
            parts.append(tag)
    if len(parts) == 0:
        return None
    return ", ".join(parts)


def find_room_number_in_text(review):
    """A room number the guest wrote, for example "room 412", or None.

    Uses the same pattern as privacy cleaning, so every number found here is
    one that the LLM never sees.
    """
    for text in [review.get("negative_review", ""), review.get("positive_review", "")]:
        match = ROOM_PATTERN.search(text or "")
        if match is not None:
            numbers = re.findall(r"\d+", match.group(0))
            return numbers[-1]
    return None


def load_booking_rooms(path):
    """Read a booking system export: reservation_id -> {"room": ..., "guest": ...}.

    Columns: reservation_id, room_number, and optional guest_name.
    """
    bookings = {}
    with open(path, encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            reservation = (row.get("reservation_id") or "").strip()
            if reservation == "":
                continue
            bookings[reservation] = {
                "room": (row.get("room_number") or "").strip(),
                "guest": (row.get("guest_name") or "").strip(),
            }
    return bookings


def find_booking(review, booking_rooms):
    """The booking of this review: {"room": ..., "guest": ...}, or an empty booking.

    Tests may give just a room number as text, for example {"R-1": "101"}.
    """
    reservation = review.get("reservation_id") or ""
    if not booking_rooms or reservation not in booking_rooms:
        return {"room": "", "guest": ""}
    booking = booking_rooms[reservation]
    if isinstance(booking, str):
        return {"room": booking, "guest": ""}
    return booking


def find_guest(review, booking_rooms=None):
    """The guest's name as text, for example "Sofia Marin (from the booking system)", or None."""
    from_booking = find_booking(review, booking_rooms)["guest"]
    if from_booking:
        return from_booking + " (from the booking system)"
    from_review = (review.get("guest_name") or "").strip()
    if from_review:
        return from_review + " (from the review)"
    return None


def find_room(review, booking_rooms=None):
    """The room as text, for example "215 (from the booking system)", or None when nobody knows it."""
    from_booking = find_booking(review, booking_rooms)["room"]
    if from_booking:
        return from_booking + " (from the booking system)"
    written = find_room_number_in_text(review)
    if written is not None:
        return written + " (written by the guest)"
    return None


def room_lines(review, booking_rooms=None):
    """The guest and room lines for a card description."""
    lines = []
    guest = find_guest(review, booking_rooms)
    lines.append("Guest: " + (guest or "not known"))
    room = find_room(review, booking_rooms)
    lines.append("Room: " + (room or "not known"))

    tags = read_tags(review.get("tags"))
    lines.append("Room type: " + (find_room_type(tags) or "not known"))
    stay = find_stay(tags)
    if stay is not None:
        lines.append("Stay: " + stay)
    return lines
