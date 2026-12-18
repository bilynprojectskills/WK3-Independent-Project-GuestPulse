"""GuestPulse web app: run GuestPulse in the browser, without the terminal.

Start it with:
    streamlit run app.py

The app is a front door to the same engine as the command line: it collects the data,
runs Python's privacy scan, asks for one approval, then calls run() in src/integration.py
and shows every step live. Checks, the LLM, Trello, duplicates and the run lock work
exactly as on the command line.

Privacy: uploaded files and the approval record are saved in data/app/, which git ignores.
Keys stay in .env and are never shown on the page.
"""

import csv
import os
import time

import streamlit as st

from src.input_validation import load_reviews
from src.integration import run, save_log
from src.output_validation import ROOM_LOOKUP
from src.privacy import clean_review, find_privacy_risks
from src.room_details import find_guest, load_booking_rooms

APP_FOLDER = os.path.join("data", "app")  # private: data/ is ignored by git
BOOKING_EXAMPLE = "examples/booking_system_rooms.csv"

# Sample data: reviews, plus the booking system export when there is one.
SAMPLES = {
    "Demo: missing laptop and cold breakfast": ("examples/demo_review.csv", BOOKING_EXAMPLE),
    "Practice: no hot water and rude reception": ("examples/practice_review.csv", BOOKING_EXAMPLE),
    "One review for every team (6 reviews)": ("examples/input_all_lists.csv", BOOKING_EXAMPLE),
    "Rooms from the booking system (2 reviews)": ("examples/input_room_example.csv", BOOKING_EXAMPLE),
    "Live demo: 7 reviews, 2 with input problems": ("examples/demo_live.csv", BOOKING_EXAMPLE),
}
if os.path.exists("data/ParkGrand_100_rooms.csv"):
    SAMPLES["Real Kaggle reviews, private file (100 reviews)"] = ("data/ParkGrand_100_rooms.csv", None)

# Plain words for each step, for hotel staff who are not technical.
STEP_ICONS = {"privacy": "🔒", "ai": "📖", "check": "✔️", "route": "👥", "trello": "📋", "done": "↺"}
STEP_NAMES = {"privacy": "Privacy", "ai": "Reading the review", "check": "Double-check", "route": "Team and priority",
              "trello": "Trello", "done": "Already done"}

RESULT_WORDS = {
    "DELIVERED": "✅ Tasks created",
    "PARTLY_DELIVERED": "⚠️ Some tasks created, the rest follow next run",
    "NO_ACTION": "➖ No complaint found",
    "DUPLICATE": "↺ Already done before",
    "PRIVACY_HOLD": "🔒 Kept private, not sent",
    "LLM_UNAVAILABLE": "❌ AI did not answer",
    "LLM_JSON": "❌ AI answer unreadable",
    "LLM_SCHEMA": "❌ AI answer broke the rules",
    "LLM_EVIDENCE": "❌ AI quoted words the guest did not write",
    "OUTPUT_INVALID": "❌ Card failed the checks",
    "DELIVERY_AUTH": "❌ Trello refused the key",
    "DELIVERY_REJECTED": "❌ Trello refused a card",
    "DELIVERY_RETRY": "⏳ Trello busy, try later",
    "DELIVERY_UNKNOWN": "⏳ Trello did not answer, checked next run",
}
TEAMS = ["Security", "Maintenance", "Housekeeping", "Reception", "Food and Beverage", "Management", "Manual Review"]


def save_upload(uploaded_file, name):
    """Save an uploaded file in the private app folder and return its path."""
    os.makedirs(APP_FOLDER, exist_ok=True)
    path = os.path.join(APP_FOLDER, name)
    with open(path, "wb") as file:
        file.write(uploaded_file.getbuffer())
    return path


def save_approval_record(reviews, approved_ids):
    """Keep a record of what the person approved, in the same format as data/approval.csv."""
    os.makedirs(APP_FOLDER, exist_ok=True)
    with open(os.path.join(APP_FOLDER, "approval.csv"), "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["review_id", "row", "negative_review_cleaned", "positive_review_cleaned", "approved"])
        for review in reviews:
            cleaned = clean_review(review)
            writer.writerow([review["review_id"], review["row"], cleaned["negative_review"], cleaned["positive_review"],
                             "yes" if review["review_id"] in approved_ids else "no"])


def board_link():
    """The Trello board's address. Only the board ID is read from .env, never a key."""
    from dotenv import load_dotenv

    load_dotenv()
    board_id = (os.getenv("TRELLO_BOARD_ID") or "").strip()
    return "https://trello.com/b/" + board_id if board_id else None


def short(text, length=110):
    return text if len(text) <= length else text[:length] + "…"


def guest_names(reviews, rooms_path):
    """Row -> guest name, for the result table. Shown on screen only, never written to the log."""
    bookings = load_booking_rooms(rooms_path) if rooms_path else None
    names = {}
    for review in reviews:
        guest = find_guest(review, bookings)
        names[review["row"]] = guest.split(" (from")[0] if guest else "not known"
    return names


LOGO = "assets/guestpulse_logo.png"
ICON = "assets/guestpulse_icon.png"
RED = "#DD0223"


def chip(text, kind=""):
    return '<span class="chip ' + kind + '">' + text + "</span>"


def plural(number, word):
    return str(number) + " " + word + ("" if number == 1 else "s")


# ------------------------------------------------------------------ page

st.set_page_config(page_title="GuestPulse", page_icon=ICON, layout="centered")
st.markdown(
    """<style>
    #MainMenu, footer {visibility:hidden;}
    header[data-testid="stHeader"] {background:transparent;}
    .block-container {padding-top: 1.4rem; max-width: 860px;}
    h3, h4 {letter-spacing:-.3px;}
    .tagline {color:#555; font-size:1rem; margin:-.2rem 0 1rem;}
    .steps {display:grid; grid-template-columns:repeat(3,1fr); gap:10px; margin:.2rem 0 1.1rem;}
    .steps div {background:#F5F5F5; border-radius:10px; padding:10px 12px; font-size:.9rem; color:#222;}
    .steps b {display:inline-block; width:22px; height:22px; border-radius:50%; background:#DD0223; color:#fff;
              text-align:center; line-height:22px; font-size:.8rem; margin-right:8px;}
    .chips {display:flex; gap:8px; flex-wrap:wrap; margin:.2rem 0 .7rem;}
    .chip {background:#F1F1F1; color:#222; border-radius:999px; padding:4px 12px; font-size:.86rem; font-weight:600;}
    .chip.ok::before {content:"✓ "; color:#1E8E4E;}
    .chip.warn {background:#FDE8EB; color:#B00020;}
    .mode {border-radius:10px; padding:9px 14px; font-size:.9rem; margin-bottom:.8rem;}
    .mode.practice {background:#F5F5F5; color:#444;}
    .mode.live {background:#FDE8EB; color:#8A0018; border-left:4px solid #DD0223;}
    .teams {display:grid; grid-template-columns:repeat(7,1fr); gap:8px; margin:.5rem 0 1rem;}
    .team {border:1px solid #E6E6E6; border-radius:12px; padding:9px 10px;}
    .team .n {font-size:1.7rem; font-weight:800; color:#DD0223; line-height:1.1;}
    .team .t {font-size:.78rem; color:#333; line-height:1.2;} .team.zero .n {color:#C8C8C8;} .team.zero .t {color:#999;}
    button[data-testid="stBaseButton-primary"] {background:#111; border-color:#111; font-weight:600; padding:.6rem 1rem;}
    button[data-testid="stBaseButton-primary"]:hover {background:#DD0223; border-color:#DD0223;}
    div[data-testid="stMetricValue"] {font-weight:700;}
    </style>""",
    unsafe_allow_html=True,
)

left, right = st.columns([3, 1], vertical_alignment="center")
with left:
    st.image(LOGO, width=300)
with right:
    live = st.toggle("Live", key="live", help="Off: a practice run. Nothing leaves this computer. "
                     "On: the reviews are read by the AI and tasks are created on the Trello board.")
    with st.popover("Settings", width="stretch"):
        slow = st.toggle("Show each step slowly", value=True, key="slow",
                         help="Pauses briefly after each step, so people can follow the process.")
        link = board_link()
        if link:
            st.link_button("Open the Trello board", link, width="stretch")

st.markdown('<div class="tagline">Guest reviews in. Clear tasks out, for the right team.</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="steps"><div><b>1</b>Choose the reviews</div>'
    '<div><b>2</b>Private details are hidden, you approve</div>'
    '<div><b>3</b>Each team gets its task in Trello</div></div>',
    unsafe_allow_html=True,
)
if live:
    st.markdown('<div class="mode live"><b>Live.</b> Tasks will be created on the Trello board. '
                'Reviews that were done before are skipped.</div>', unsafe_allow_html=True)
else:
    st.markdown('<div class="mode practice"><b>Practice run.</b> Nothing is sent anywhere. '
                'Switch on <b>Live</b> to create real tasks.</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ start: data

start = st.container(border=True)
with start:
    st.markdown("#### Choose the reviews")
    source = st.radio("Data", ["Sample reviews", "Upload my file"], horizontal=True, key="source",
                      label_visibility="collapsed")
    input_path = None
    rooms_path = None
    if source == "Sample reviews":
        sample = st.selectbox("Sample", list(SAMPLES.keys()), key="sample", label_visibility="collapsed")
        input_path, rooms_path = SAMPLES[sample]
    else:
        col_a, col_b = st.columns(2)
        with col_a:
            reviews_file = st.file_uploader("Guest reviews (CSV file)", type="csv", key="reviews_file")
            if reviews_file is not None:
                input_path = save_upload(reviews_file, "reviews.csv")
        with col_b:
            rooms_file = st.file_uploader("Booking list (optional)", type="csv", key="rooms_file",
                                          help="Columns reservation_id, room_number and guest_name. "
                                               "Puts the guest's name and room on each task.")
            if rooms_file is not None:
                rooms_path = save_upload(rooms_file, "booking_rooms.csv")

if input_path is None:
    st.stop()

try:
    reviews, problems = load_reviews(input_path)
except ValueError as error:
    st.error(str(error))
    st.stop()

# The privacy scan runs at once: no clicks needed.
passed = []
flagged = []
for review in reviews:
    cleaned = clean_review(review)
    reasons = find_privacy_risks(cleaned)
    if reasons:
        flagged.append({"Send": False, "Row": review["row"], "Why": ", ".join(reasons),
                        "Review (private details hidden)": short(cleaned["negative_review"] + " | " +
                                                                 cleaned["positive_review"], 160),
                        "id": review["review_id"]})
    else:
        passed.append(review["review_id"])

with start:
    chips = [chip(plural(len(reviews), "review") + " ready", "ok"),
             chip("Private details hidden in " + str(len(passed)), "ok")]
    if flagged:
        chips.append(chip(str(len(flagged)) + " need a look", "warn"))
    if problems:
        chips.append(chip(plural(len(problems), "row") + " could not be read", "warn"))
    chips.append(chip("Guest names and rooms from the booking list", "ok") if rooms_path else chip("No booking list"))
    st.markdown('<div class="chips">' + "".join(chips) + "</div>", unsafe_allow_html=True)

    send_flagged = []
    if flagged:
        with st.expander(plural(len(flagged), "review") + " may contain private details. Please check.", expanded=True):
            st.caption("We found what may be a name, a health detail or a private occasion. "
                       "These reviews stay on this computer unless you tick Send.")
            edited = st.data_editor(
                [{key: value for key, value in row.items() if key != "id"} for row in flagged],
                hide_index=True, width="stretch", key="flagged_" + input_path,
                disabled=["Row", "Why", "Review (private details hidden)"],
                column_config={"Send": st.column_config.CheckboxColumn(width="small")},
            )
            for row, original in zip(edited, flagged):
                if row["Send"]:
                    send_flagged.append(original["id"])
    if problems:
        with st.expander("Why " + plural(len(problems), "row") + " could not be read"):
            st.dataframe([{"Row": p["row"], "Reason": p["message"]} for p in problems],
                         hide_index=True, width="stretch")

    if len(reviews) == 0:
        st.stop()

    approved_ids = set(passed) | set(send_flagged)
    count = len(reviews) if not live else min(len(reviews), 10)
    if len(reviews) > 1:
        with st.expander("How many reviews"):
            count = st.number_input("Reviews to process, from the top of the file", min_value=1, max_value=len(reviews),
                                    value=count, key="count_" + input_path + str(live))
    to_send = len([r for r in reviews[:count] if r["review_id"] in approved_ids])

    label = ("Approve " + plural(to_send, "review") + " and create tasks") if live else \
            ("Approve " + plural(to_send, "review") + " and practise")
    go = st.button(label, type="primary", disabled=to_send == 0, key="go", width="stretch")
    if live:
        st.caption("Uses the AI: about " + format(to_send * 600, ",") + " tokens.")

# ------------------------------------------------------------------ run

if go:
    if live:
        save_approval_record(reviews, approved_ids)
    st.session_state["results"] = None
    progress = st.progress(0.0, text="Starting…")
    counters = st.empty()
    panel = st.empty()
    seen_rows = []
    current = {"row": None, "lines": []}
    log = []
    totals = {"cards": 0, "held": 0}

    def show_counters():
        with counters.container():
            k1, k2, k3 = st.columns(3)
            k1.metric("Reviews done", len(seen_rows))
            k2.metric("Tasks created", totals["cards"])
            k3.metric("Kept private", totals["held"])

    def on_step(row, step, text):
        """Called by the engine after every step: update the live panel."""
        if row != current["row"]:
            current["row"] = row
            current["lines"] = []
            seen_rows.append(row)
            progress.progress(min(len(seen_rows) / count, 1.0), text="Review " + str(len(seen_rows)) + " of " + str(count))
        if step == "trello" and text.endswith("card created"):
            totals["cards"] += 1
        if step == "privacy" and text.startswith("Not approved"):
            totals["held"] += 1
        current["lines"].append(STEP_ICONS[step] + " **" + STEP_NAMES[step] + "** · " + text)
        log.append({"Row": row, "Step": STEP_NAMES[step], "What happened": text})
        with panel.container(border=True):
            st.markdown("**Working on the review in row " + str(row) + "**")
            for line in current["lines"]:
                st.markdown(line)
        show_counters()
        if slow:
            time.sleep(0.4)

    show_counters()
    try:
        entries, run_problems = run(input_path, live, limit=count, rooms_path=rooms_path,
                                    approved_ids=approved_ids, on_step=on_step)
        save_log(entries, run_problems, live)
        counters.empty()
        panel.empty()
        progress.empty()
        st.session_state["results"] = {"entries": entries, "live": live, "log": log,
                                       "guests": guest_names(reviews, rooms_path)}
    except SystemExit as stop:
        # run() stops with a clear message, for example when another live run is going on.
        st.error(str(stop))

# ------------------------------------------------------------------ results

results = st.session_state.get("results")
if results:
    entries = results["entries"]
    cards = [card for entry in entries for card in entry["cards"] if card["status"] == "DELIVERED"]
    teams_used = len(set(card["list"] for card in cards))
    st.markdown("### Done: " + plural(len(cards), "new task") + " for " + plural(teams_used, "team"))
    if not results["live"]:
        st.caption("Practice run: these tasks were not sent to Trello.")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Reviews", len(entries))
    k2.metric("New tasks", len(cards))
    k3.metric("Kept private", sum(1 for e in entries if e["status"] == "PRIVACY_HOLD"))
    k4.metric("Already done before", sum(1 for e in entries if e["status"] == "DUPLICATE"))

    tiles = []
    for team in TEAMS:
        number = sum(1 for card in cards if card["list"] == team)
        tiles.append('<div class="team' + ("" if number else " zero") + '"><div class="n">' + str(number) +
                     '</div><div class="t">' + team + "</div></div>")
    st.markdown('<div class="teams">' + "".join(tiles) + "</div>", unsafe_allow_html=True)

    table = []
    for entry in entries:
        names = []
        for card in entry["cards"]:
            names.append("Management (find the room)" if card["category"] == ROOM_LOOKUP else card["list"] + " (" + card["category"] + ")")
        table.append({"Row": entry["row"], "Guest": results["guests"].get(entry["row"], "not known"),
                      "Result": RESULT_WORDS.get(entry["status"], entry["status"]), "Tasks for": ", ".join(names)})
    st.dataframe(table, hide_index=True, width="stretch")

    if results["live"] and cards:
        with st.expander("Open the tasks in Trello", expanded=True):
            for entry in entries:
                for card in entry["cards"]:
                    if card["card_id"]:
                        name = "Find the room" if card["category"] == ROOM_LOOKUP else card["category"]
                        st.markdown("Row " + str(entry["row"]) + " · " + card["list"] + " · [" + name +
                                    "](https://trello.com/c/" + card["card_id"] + ")")
        st.caption("AI usage: " + format(sum(e["tokens"] for e in entries), ",") + " tokens.")
    with st.expander("See every step"):
        st.dataframe(results["log"], hide_index=True, width="stretch")
