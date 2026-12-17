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
}
if os.path.exists("data/ParkGrand_100_rooms.csv"):
    SAMPLES["Real Kaggle reviews, private file (100 reviews)"] = ("data/ParkGrand_100_rooms.csv", None)

STEP_ICONS = {"privacy": "🔒", "ai": "🤖", "check": "🐍", "route": "🗂️", "trello": "📋", "done": "↺"}
STEP_NAMES = {"privacy": "Privacy", "ai": "AI", "check": "Python check", "route": "Team and priority",
              "trello": "Trello", "done": "Duplicate check"}

RESULT_WORDS = {
    "DELIVERED": "✅ Cards created",
    "PARTLY_DELIVERED": "⚠️ Some cards created, the rest follow next run",
    "NO_ACTION": "➖ No complaint",
    "DUPLICATE": "↺ Already done",
    "PRIVACY_HOLD": "🔒 Held for privacy",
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


# The GuestPulse logo, drawn in SVG: a teal speech bubble with a white pulse line.
LOGO = """<svg width="46" height="46" viewBox="0 0 48 48" aria-hidden="true">
<path d="M8 4h32a6 6 0 0 1 6 6v20a6 6 0 0 1-6 6H20l-9 8v-8H8a6 6 0 0 1-6-6V10a6 6 0 0 1 6-6z" fill="#0B6E66"/>
<polyline points="8,21 16,21 19,14 24,28 28,17 31,21 40,21" fill="none" stroke="#fff" stroke-width="3"
 stroke-linecap="round" stroke-linejoin="round"/></svg>"""

TEAM_COLOURS = {"Security": "#C2410C", "Maintenance": "#B45309", "Housekeeping": "#0B6E66", "Reception": "#2563EB",
                "Food and Beverage": "#7C3AED", "Management": "#13293D", "Manual Review": "#6B7280"}


def chip(text, kind=""):
    return '<span class="chip ' + kind + '">' + text + "</span>"


# ------------------------------------------------------------------ page

st.set_page_config(page_title="GuestPulse", page_icon="💬", layout="centered")
st.markdown(
    """<style>
    .block-container {padding-top: 1.6rem; max-width: 880px;}
    .brand {display:flex; align-items:center; gap:12px;}
    .brand .name {font-size:2rem; font-weight:800; letter-spacing:-.5px; line-height:1;}
    .brand .name .g {color:#13293D;} .brand .name .p {color:#0B6E66;}
    .brand .tag {color:#5B6B7A; font-size:.95rem; margin-top:4px;}
    .how {display:flex; gap:5px; flex-wrap:wrap; margin:.9rem 0 .4rem;}
    .how span {background:#F2F7F6; color:#13293D; border-radius:8px; padding:4px 8px; font-size:.76rem; white-space:nowrap;}
    .how span.ai {background:#EEF0FB; color:#3730A3;} .how span.you {background:#FFF6E5; color:#8A5300;}
    .how b {color:#0B6E66; margin-right:4px;}
    .chips {display:flex; gap:8px; flex-wrap:wrap; margin:.3rem 0 .6rem;}
    .chip {background:#E7F3F1; color:#0B6E66; border-radius:999px; padding:4px 12px; font-size:.88rem; font-weight:600;}
    .chip.warn {background:#FFF1E0; color:#9A4A00;} .chip.grey {background:#EEF1F4; color:#44546A;}
    .mode {text-align:right; font-size:.85rem; color:#5B6B7A;}
    .teams {display:grid; grid-template-columns:repeat(auto-fill,minmax(150px,1fr)); gap:10px; margin:.4rem 0 1rem;}
    .team {border:1px solid #E3EAE9; border-radius:12px; padding:10px 12px; background:#fff;}
    .team .n {font-size:1.6rem; font-weight:800; color:#13293D; line-height:1.1;}
    .team .t {font-size:.85rem; color:#5B6B7A;} .team.zero {opacity:.45;}
    .team i {display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px;}
    div[data-testid="stMetricValue"] {color:#13293D;}
    </style>""",
    unsafe_allow_html=True,
)

left, right = st.columns([3, 1], vertical_alignment="center")
with left:
    st.markdown('<div class="brand">' + LOGO + '<div><div class="name"><span class="g">Guest</span><span class="p">Pulse'
                '</span></div><div class="tag">Guest reviews in. Ready-to-act tasks out, for the right team.</div></div></div>',
                unsafe_allow_html=True)
with right:
    live = st.toggle("Live mode", key="live", help="Off: a fake AI and a fake Trello, free and offline. "
                     "On: real OpenAI (about 600 tokens per review) and the Trello test board.")
    with st.popover("Settings", width="stretch"):
        slow = st.toggle("Show each step slowly", value=True, key="slow",
                         help="Pauses briefly after each step, so people can follow the process.")
        link = board_link()
        if link:
            st.link_button("Open the Trello board", link, width="stretch")

st.markdown(
    '<div class="how"><span><b>1</b>Python checks data</span><span><b>2</b>Python hides personal details</span>'
    '<span class="you"><b>3</b>You approve once</span><span class="ai"><b>4</b>AI finds complaints</span>'
    '<span><b>5</b>Python checks the AI</span><span><b>6</b>Cards for each team</span></div>',
    unsafe_allow_html=True,
)
if live:
    st.warning("**Live mode.** Uses OpenAI tokens and creates real cards on the Trello test board. "
               "Reviews already done are skipped for free.", icon="⚡")

# ------------------------------------------------------------------ start: data

start = st.container(border=True)
with start:
    st.markdown("#### Start")
    source = st.radio("Data", ["Sample data", "Your files"], horizontal=True, key="source", label_visibility="collapsed")
    input_path = None
    rooms_path = None
    if source == "Sample data":
        sample = st.selectbox("Sample", list(SAMPLES.keys()), key="sample", label_visibility="collapsed")
        input_path, rooms_path = SAMPLES[sample]
    else:
        col_a, col_b = st.columns(2)
        with col_a:
            reviews_file = st.file_uploader("Reviews (CSV)", type="csv", key="reviews_file")
            if reviews_file is not None:
                input_path = save_upload(reviews_file, "reviews.csv")
        with col_b:
            rooms_file = st.file_uploader("Booking system export (optional)", type="csv", key="rooms_file",
                                          help="Columns reservation_id, room_number and guest_name. "
                                               "Gives the guest's name and the exact room on each card.")
            if rooms_file is not None:
                rooms_path = save_upload(rooms_file, "booking_rooms.csv")

if input_path is None:
    st.stop()

try:
    reviews, problems = load_reviews(input_path)
except ValueError as error:
    st.error(str(error))
    st.stop()

# Python's privacy scan runs at once: no clicks needed.
passed = []
flagged = []
for review in reviews:
    cleaned = clean_review(review)
    reasons = find_privacy_risks(cleaned)
    if reasons:
        flagged.append({"Send": False, "Row": review["row"], "Why": ", ".join(reasons),
                        "Review (cleaned)": short(cleaned["negative_review"] + " | " + cleaned["positive_review"], 160),
                        "id": review["review_id"]})
    else:
        passed.append(review["review_id"])

with start:
    chips = [chip(str(len(reviews)) + (" review ready" if len(reviews) == 1 else " reviews ready")), chip(str(len(passed)) + " passed the privacy scan")]
    if flagged:
        chips.append(chip(str(len(flagged)) + " need a look", "warn"))
    if problems:
        chips.append(chip(str(len(problems)) + " rows rejected", "warn"))
    chips.append(chip("Booking system connected" if rooms_path else "No booking system", "grey"))
    st.markdown('<div class="chips">' + "".join(chips) + "</div>", unsafe_allow_html=True)

    send_flagged = []
    if flagged:
        with st.expander("👀 " + str(len(flagged)) + " review(s) need a look before they go to the AI", expanded=True):
            st.caption("Python found signs of a name, a health detail or a private occasion. "
                       "These stay on this computer unless you tick Send.")
            edited = st.data_editor(
                [{key: value for key, value in row.items() if key != "id"} for row in flagged],
                hide_index=True, width="stretch", key="flagged_" + input_path,
                disabled=["Row", "Why", "Review (cleaned)"],
                column_config={"Send": st.column_config.CheckboxColumn(width="small")},
            )
            for row, original in zip(edited, flagged):
                if row["Send"]:
                    send_flagged.append(original["id"])
    if problems:
        with st.expander("Why Python rejected " + str(len(problems)) + " row(s)"):
            st.dataframe([{"Row": p["row"], "Code": p["code"], "Reason": p["message"]} for p in problems],
                         hide_index=True, width="stretch")

    if len(reviews) == 0:
        st.stop()

    approved_ids = set(passed) | set(send_flagged)
    count = len(reviews) if not live else min(len(reviews), 10)
    if len(reviews) > 1:
        with st.expander("How many reviews"):
            count = st.number_input("Reviews to process (from the top of the file)", min_value=1, max_value=len(reviews),
                                    value=count, key="count_" + input_path + str(live))
    to_send = len([r for r in reviews[:count] if r["review_id"] in approved_ids])
    if live:
        st.caption("About " + format(to_send * 600, ",") + " tokens.")

    label = ("Approve " + str(to_send) + " review(s) and create Trello cards") if live else \
            ("Approve " + str(to_send) + " review(s) and run the test")
    go = st.button(label, type="primary", disabled=to_send == 0, key="go", width="stretch", icon="✅")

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
    totals = {"ai": 0, "cards": 0, "held": 0}

    def show_counters():
        with counters.container():
            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Reviews processed", len(seen_rows))
            k2.metric("Sent to the AI", totals["ai"])
            k3.metric("Cards", totals["cards"])
            k4.metric("Held for privacy", totals["held"])

    def on_step(row, step, text):
        """Called by the engine after every step: update the live panel."""
        if row != current["row"]:
            current["row"] = row
            current["lines"] = []
            seen_rows.append(row)
            progress.progress(min(len(seen_rows) / count, 1.0), text="Review " + str(len(seen_rows)) + " of " + str(count))
        if step == "ai" and text.startswith("Reading"):
            totals["ai"] += 1
        if step == "trello" and text.endswith("card created"):
            totals["cards"] += 1
        if step == "privacy" and text.startswith("Not approved"):
            totals["held"] += 1
        current["lines"].append(STEP_ICONS[step] + " **" + STEP_NAMES[step] + "** · " + text)
        log.append({"Row": row, "Step": STEP_NAMES[step], "What happened": text})
        with panel.container(border=True):
            st.markdown("**Now: review in row " + str(row) + "**")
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
        progress.progress(1.0, text="Done")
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
    st.markdown("### " + str(len(cards)) + " new card(s) for " + str(teams_used) + " team(s)")
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Reviews", len(entries))
    k2.metric("Sent to the AI", sum(1 for e in entries if e["status"] not in ("PRIVACY_HOLD", "DUPLICATE")
                                    and e["message"] != "continued from an earlier run"))
    k3.metric("New cards", len(cards))
    k4.metric("Tokens", format(sum(e["tokens"] for e in entries), ","))

    tiles = []
    for team in TEAMS:
        number = sum(1 for card in cards if card["list"] == team)
        tiles.append('<div class="team' + ("" if number else " zero") + '"><div class="n">' + str(number) +
                     '</div><div class="t"><i style="background:' + TEAM_COLOURS[team] + '"></i>' + team + "</div></div>")
    st.markdown('<div class="teams">' + "".join(tiles) + "</div>", unsafe_allow_html=True)

    table = []
    for entry in entries:
        names = []
        for card in entry["cards"]:
            names.append("Management (find the room)" if card["category"] == ROOM_LOOKUP else card["list"] + " (" + card["category"] + ")")
        table.append({"Row": entry["row"], "Guest": results["guests"].get(entry["row"], "not known"),
                      "Result": RESULT_WORDS.get(entry["status"], entry["status"]), "Cards": ", ".join(names)})
    st.dataframe(table, hide_index=True, width="stretch")

    if results["live"] and cards:
        with st.expander("Open the cards in Trello", expanded=True):
            for entry in entries:
                for card in entry["cards"]:
                    if card["card_id"]:
                        name = "Find the room" if card["category"] == ROOM_LOOKUP else card["category"]
                        st.markdown("Row " + str(entry["row"]) + " · " + card["list"] + " · [" + name +
                                    "](https://trello.com/c/" + card["card_id"] + ")")
    with st.expander("See every step"):
        st.dataframe(results["log"], hide_index=True, width="stretch")
