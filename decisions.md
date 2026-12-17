# Decision log

## 14 December 2026 (Day 1)

| Topic | Decision | Status |
|---|---|---|
| Hotel | The Park Grand London Paddington | Confirmed |
| Address in the CSV | 1 3 Queens Garden Westminster Borough London W2 3BA United Kingdom | Checked in the notebook |
| Number of reviews | 1,770, dated 2015-08-04 to 2017-08-03 | Checked in the notebook |
| Tutor feedback | Good idea, it can solve the problem. Continue with it. | Confirmed |
| Cards per review | One card per complaint category | Assumption, not discussed with tutor |
| Praise-only reviews | Written to the log, no card | Assumption, not discussed with tutor |
| Solo or pair | Solo | Assumption, not discussed with tutor |
| Categories | 13 categories. Six were added to the first draft: room_size, noise, wifi_tv, staff_service, room_condition, security. | Confirmed |
| Theft and safety reports | Own category `security`, sent to the Security list | Confirmed |
| Priority of `security` | High | Confirmed |
| Privacy before the LLM | Python removes emails, phone numbers and room numbers. A person approves each review before it is sent. | Confirmed |
| Privacy of the repository | Real CSV files are ignored by git | Confirmed |
| agents.md | Approved. Commands are written for Git Bash. | Confirmed |
| Trello | Private board "GuestPulse Test" with seven lists | Created by the owner, not yet tested through the API |
| Source file | Hotel_Reviews.csv, SHA-256 fingerprint `a4810c2757934f0a826a1b16a437eb67a38be45b1a22ad56772afce0b6c11af9` | Recorded |

## Day 1 sign-off

**Course tasks**

- [x] Use case chosen
- [x] Source and destination systems named
- [x] Input, LLM and output contracts written
- [x] `agents.md` created
- [x] Success criteria and scope limits defined
- [x] System flow drawn and trust boundaries identified

**Own checks**

- [x] Tutor feedback recorded
- [x] Hotel name, address and number of reviews checked
- [x] Category rules checked against three real reviews
- [x] Trello test board created
- [x] License of the Kaggle dataset checked: CC0, Public Domain
- [ ] 30 evaluation reviews labelled by hand in `data/GuestPulse-30.csv`. Must be done before the first LLM run on Wednesday.

## Plan for Tuesday

1. Set up the project: `requirements.txt`, `.env.example`, folders and made-up examples
2. Load the CSV and check the input
3. Build the fake Trello client, then connect to the test board
4. Test both connections without the LLM

## 15 December 2026 (Day 2)

| Topic | Decision | Status |
|---|---|---|
| Mild complaints | They count. Added as rule 9 in `contracts.md`. | Confirmed |
| Duplicates | Repeats inside one file are caught while loading (`DUPLICATE`). Reviews that already have cards are caught on Thursday, with the delivery record. | Confirmed |
| GitHub repository | Name `WK3-Independent-Project-GuestPulse`, description `WK3 Independent Project \| GuestPulse` | Confirmed |
| Repository visibility | Private while building. Public on Friday, after every file is checked. | Confirmed |
| LLM provider | OpenAI API with the key provided by the school. The key stays in `.env`. | Confirmed |
| Model name | Ask the teacher which model the school key allows | Open, needed before Wednesday |
| Coding agent | Claude Code, guided by `agents.md` | Confirmed |
| Order of input checks | The hotel check runs first, so other hotels in the full Kaggle file are skipped, not reported as errors | Confirmed on 15 December 2026 |
| Problems per row | The checker reports the first problem it finds in a row | Confirmed on 15 December 2026 |
| Invalid example file | 8 rows: one per rejection rule, plus an original and its duplicate. An `expected_code` column holds the expected result. | Confirmed |
| Example file format | Input examples are CSV, because the input system is a CSV file. LLM and output examples will be JSON. | Confirmed |
| Trello connection | One made-up test card sent to the Security list and read back. Card ID `6b215499303d27933f4a657f`. | Done |
| Python environment | `.venv` inside `project-1`, Python 3.14.10, packages pinned in `requirements.txt` | Done |

## 16 December 2026 (Day 3)

| Topic | Decision | Status |
|---|---|---|
| Model | `gpt-5.4-mini`. It scored best on the prompt test cases, and its remaining mistake is always caught by Python. Details in `evidence/day3_2026-12-16_prompt_tests.md`. | Chosen by test. Teacher to confirm the school key may be used for it. |
| Prompt test method | 17 made-up reviews with known answers in `examples/prompt_test_cases.json`, run with `src/prompt_check.py`. The 30 evaluation reviews are not used. | Chosen while building |
| Prompt changes | Round 2: clearer rules for security, mild complaints, repeated categories and instructions inside reviews. Round 3: a final self-check sentence. | Done |
| Shorter prompt | Repeated and unused words removed, same rules. 774 to 582 tokens per review. | Approved by the owner, tested |
| Water on the floor | The first short prompt dropped "water on the floor with no danger is plumbing" (rule 4). Restored, and a 17th test case added. 17 of 17 in two runs. Plumbing goes to Maintenance. | Confirmed by the owner, tested |
| Repeated category in an LLM answer | Python checks every complaint, then keeps the first of each category. Before, the whole answer was rejected (`LLM_SCHEMA`), which lost 4 of 30 evaluation reviews. `contracts.md` updated. | Approved by the owner after evaluation run 1 |
| `PARTLY_DELIVERED` | A label in the run log when only some cards of a review were delivered. It is not a contract error code. | Chosen while building |
| README framing | GuestPulse is described as a tool for any business with reviews. The build and tests stay one hotel. | Confirmed by the owner |
| Repository visibility | Made public on 16 December, earlier than planned. A scan found no secret values in any commit. | Done by the owner |
| Delivery record | Saved in `data/delivery_record.json` (private, because planned cards contain guest quotes). Dry runs and tests keep it in memory only. | Chosen while building |
| Reviews with no complaint | Saved in the record too, so a second run does not send them to the LLM again (`DUPLICATE`) | Chosen while building |
| After a timeout | The next run searches the board for the delivery key before sending again. Rejected cards are not retried. | Follows the contract |
| Approval of development reviews | 17 of 20 approved. Rows 8, 13 and 18 held (`PRIVACY_HOLD`): a staff name, a health detail, a private occasion. Suggested by the coding agent, approved by the owner. | Confirmed by the owner |
| Live test with made-up reviews | `examples/approval_examples.csv` approves the 3 made-up reviews, so the live flow can be shown without real data. 3 cards created; a second run created none. | Approved by the owner, done |
| First real end-to-end run | `ParkGrand_100.csv` row 2, approved: 2 cards (Maintenance, Management). A second run created none. | Approved by the owner, done |
| Evaluation labels | 20 labels written by the owner. The 10 empty cells were filled with `none` on the coding agent's suggestion, confirmed by the owner. | Confirmed by the owner |
| Evaluation approval | All 30 evaluation reviews approved by the owner, including 2576 (age and partner mentioned, not identifying) | Confirmed by the owner |
| Evaluation result (official) | Run 1: 18 of 30, target of 26 not met. 4 misses are answers rejected for a repeated category. | Recorded |
| Evaluation run 2 | After the merge change: 18 of 30, 0 rejected answers. 6 reviews changed result between runs. Reported separately; it does not replace the official result. No further re-runs to look for a better score. | Recorded |

## 17 December 2026 (Day 5 preparation)

| Topic | Decision | Status |
|---|---|---|
| Official evaluation result | Run 1 (18 of 30) stays the official result. Runs made after a change are reported separately. Suggested in the teacher's feedback. | Confirmed by the owner |
| Merged category keeps every quote | A repeated category is still one card, but the card now shows every different quote (`Guest also wrote`), not only the first. Suggested in the teacher's feedback. No LLM call needed; the evaluation score does not change, because it compares categories only. `contracts.md` and tests updated. | Approved by the owner, tested |
| Rehearsal and time test | Live run on rows 2 to 14 of `ParkGrand_100.csv`: 10 new reviews, 8 cards, 20 seconds. Rows 15 to 21 stay unused for the demo. | Approved by the owner, done |
| Complete cards | Every new card gets a coloured priority label, a category label, a due date from its priority (High 1 day, Review 2, Medium 3, Low 7) and a `Next steps` checklist. The owner asked for this after seeing a card that still needed manual work. `contracts.md` updated. | Approved by the owner, tested |
| Members on cards | Not added. Assigning cards to named people stays out of scope; the list shows the team. | Confirmed by the owner |
| Cards from before 17 December | The 13 cards already on the board keep their old form, because GuestPulse never changes existing cards | Follows `agents.md` |
| Failed checklist | The card stays delivered and is not sent again; the next run adds the checklist | Chosen while building |
| Label setup | 17 labels created once with `--setup-labels`. Trello refused `POST /1/labels` with the short board ID from `.env`, so labels are created through the board's own address. | Done |
| Room details on cards | Cards show the room number, room type and stay. Python finds them; the LLM never sees them. Order: booking system, then a number the guest wrote, else `not known`. | Approved by the owner |
| Room number on Trello | Allowed, because the board is private to internal teams. Still removed before the LLM. Never in logs, evidence or examples with real data. | Decided by the owner |
| Booking system link | The Kaggle data has no reservation IDs. The lookup is built and shown with a made-up export (`examples/booking_system_rooms.csv`). With a real hotel's booking system, every card would show the exact room. | Approved by the owner |
| Data file with tags | `data/ParkGrand_100_rooms.csv` (private): the same 100 reviews with the Kaggle `Tags` column added, matched by review ID. The review IDs did not change, so approvals and the delivery record still apply. The original CSV files were not changed. | Done |
| Every list tested | One made-up review per list, with made-up rooms, for the presentation screenshots: 6 new cards (Security, Housekeeping, Reception, Food and Beverage, Management, Manual Review) plus the Maintenance card from the room test | Requested by the owner, done |
| Two live runs at once | At 15:02 a second Claude Code window started by mistake ran GuestPulse at the same time. It created one extra Security card (made-up review) and its record entry was partly overwritten. The record was corrected by hand to match the board (checklist present). Its second card was never sent; its input file was replaced, so it will not be sent. | Mistake confirmed by the owner, fixed |
| Run lock | A live run now creates `data/run.lock` before reading the delivery record and removes it at the end, also after an error. A second live run stops with a clear message. Dry runs need no lock. | Approved by the owner, tested |
| Room not known | For a room complaint with no known room, the team card is sent at once and Management gets a `Find the room` card with the review date, room type and stay. Chosen by the owner over moving the card to Management (slower for urgent problems) or a label only (easy to miss). `room_size` is left out. | Chosen by the owner, tested |
| Guest name | Not on cards: the Kaggle data has none. With a booking system, the reservation gives the room and the guest name, inside the hotel's own systems and never sent to the LLM. Presented as the next step. | Confirmed by the owner, later changed (see Guest name on cards) |
| Guest name on cards | Changed by the owner: every card shows `Guest:`. Order: the booking system's `guest_name`, then the review file's optional `Guest_Name` column, else `not known`. Cards are still routed to the team at once; the `Find the room` card gives Management the name to look up the booking. The name goes only to the private board; it is never sent to the LLM (only the two cleaned texts are) and is not part of the review ID. The made-up examples have made-up names. | Chosen by the owner, tested |
| Demo review | `examples/demo_review.csv` (made up: a missing laptop and a cold breakfast, no room) is kept unrun for the live demo. A similar made-up review was rehearsed instead: 3 cards, then `DUPLICATE`. | Prepared |
| Team and Management in one card | The `Find the room` card and the team cards are linked both ways, and GuestPulse writes the first comment on the team card. Management answers there, so both teams talk in one card and nobody works outside Trello. Tagging named people is still out of scope; each team watches its own list. | Approved by the owner, tested |
| Local web app | A Streamlit page (`app.py`) so anyone with a CSV can run GuestPulse without the terminal: upload, tick approvals, run, see results with links to the cards. It only collects the inputs and calls `run()`; the engine was not changed. Approvals ticked in the app are written as the same approval sheet, in `data/app/` (private). Runs on the local computer only. Scope changed from "no user interface". | Approved by the owner, tested |
| New package | `streamlit==1.68.0` added to `requirements.txt` | Approved by the owner |
| Practice review | `examples/practice_review.csv` (made up) for recording the launch video, so `examples/demo_review.csv` stays fresh for the live demo | Prepared |
| One-click approval with a privacy scan | Ticking every review one by one does not work for thousands of reviews. Python now scans each cleaned review for signs of names, health details and private occasions. The person approves everything that passed with one button and decides only on the flagged reviews, which are held by default. Checked against the owner's own decisions: 49 of 50 the same, all 3 held reviews caught; the one difference was flagged extra ("gluten free"), the safe side. `contracts.md` updated. | Requested by the owner, tested |
| Live process view | `process_review` and `run` take an optional `on_step` function. The web app uses it to show each step live (privacy, AI, Python check, team and priority, Trello). The text may contain the guest's words, so it is shown on screen only and never logged. `run` also takes `approved_ids`, so the app passes approvals directly; it still saves an approval record in `data/app/`. | Requested by the owner, tested |
| Fake AI keywords | The fake LLM learned a few more keywords, so Test mode gives a realistic result on the sample data. It is still a fake that costs nothing. | Chosen while building |
| App look | The owner's new logo (`assets/guestpulse_logo.png`, red heart with a pulse line) sets the colours: red `#DD0223` and black. Words are for hotel staff, not developers: "Practice run" and "Live", "tasks" instead of cards, "Kept private" instead of privacy hold. One `Choose the reviews` box with one button; details open only when needed. AI token use is shown only after a live run. The result shows tasks per team and the guest's name for each review, on screen only. Replaces the first teal look of the same day. | Requested by the owner, tested |
