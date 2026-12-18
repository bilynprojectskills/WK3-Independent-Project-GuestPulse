# Independent Project | GuestPulse

GuestPulse turns customer reviews into tasks for the right team. It finds the complaints in each review and creates a Trello card for the team that should look into each one.

This project tests the idea on one hotel, using real Booking.com reviews.

**Presentation:** [GuestPulse-Presentation.pdf](live-demo/GuestPulse-Presentation.pdf) (optional: [open the interactive version online](https://claude.ai/artifact/USGVAxYs9QGuFBNWtDmR7i))


## The problem

Hotels receive many written reviews. One review can contain praise and several complaints for different teams. Someone has to read each review, find the complaints and pass them on. Complaints are easy to miss, because guests also write them inside positive comments.

GuestPulse helps an operations manager answer one question:

> Which hotel team should investigate this complaint, and what did the guest actually write?

## Beyond hotels

The same flow could work for any business that receives written reviews and has teams to act on them, for example an online shop, a retail chain or a restaurant. Only the categories and the team for each category would change.

This is a future idea. This project builds and tests the hotel version only. See [Scope](#scope).

## Who uses it

| Person | What they get |
|---|---|
| Operations manager | A Trello board with complaints sorted by team and priority |
| Team lead, for example Housekeeping | A short card with the complaint, the guest's own words and the review date |

## The two systems

| | System | Role |
|---|---|---|
| Input | CSV file with Booking.com reviews from Kaggle | Gives the guest reviews |
| Output | Trello, through its API | Receives one card per complaint category, complete and ready to act on |

Between them, an LLM does one task: it lists the complaints in a review, each with a category and the guest's exact words. Python does everything else, including checks, routing, priorities and duplicate control.

The LLM is OpenAI `gpt-5.4-mini`. One review costs about 580 tokens. The model was chosen by testing, see [evidence/day3_2026-12-16_prompt_tests.md](evidence/day3_2026-12-16_prompt_tests.md).

Every card is filled in automatically, so staff only need to check and act:

| On the card | Example |
|---|---|
| List (the team) | Maintenance |
| Coloured priority label | `Priority: High` (red) |
| Category label | `plumbing` |
| Due date, from the priority | High 1 day, Review 2 days, Medium 3 days, Low 7 days |
| Guest | `Guest: Sofia Marin (from the booking system)`, `Guest: Sofia Marin (from the review)` or `Guest: not known` |
| Room | `Room: 215 (from the booking system)`, `Room: 308 (written by the guest)` or `Room: not known` |
| Room type and stay | `Deluxe Double Room`, `Leisure trip, Stayed 2 nights` (from the Kaggle tags) |
| Room not known | Management also gets a `Find the room` card (yellow `Room unknown` label) with the guest's name, so they can look up the booking. The two cards are linked both ways, and GuestPulse starts the conversation on the team card, so Management writes the room there and both teams work in one card |
| Checklist `Next steps` | Check the problem still exists, fix or plan the fix, comment and move to Done |
| Description | Team, priority, review date, the guest's exact words, delivery key |

Cards are not assigned to named people: the list shows which team owns the card.

The guest's name and the room number never go to the LLM; they are only printed on the internal board. The public Kaggle data has a room type for 96 of the 100 development reviews but no booking link, so the exact room is known only when the guest wrote it, and there are no guest names. In a hotel, the booking system gives the room and the guest's name for every review; this is shown with made-up data in `examples/booking_system_rooms.csv`. If only the review file has a `Guest_Name` column, the card uses that name.

The exact rules are in [contracts.md](contracts.md).

## System flow

```mermaid
flowchart TD
    CSV["CSV file"] -->|"boundary 1"| A["Check the input"]
    A -->|"valid"| B["Check for duplicates"]
    A -->|"invalid or other hotel"| S1["Stop: log the reason"]
    B -->|"new review"| C["Remove personal details"]
    B -->|"already finished"| S2["Stop: DUPLICATE"]
    C --> D["A person approves the text"]
    D -->|"approved, boundary 2"| E["LLM lists the complaints"]
    D -->|"not approved"| S3["Stop: PRIVACY_HOLD"]
    E -->|"boundary 3"| F["Check the LLM answer"]
    F -->|"complaints found"| G["Choose list and priority"]
    F -->|"no complaint"| S4["Stop: NO_ACTION"]
    F -->|"invalid answer"| S5["Stop: log the LLM error"]
    G --> H["Check and save the planned cards"]
    H -->|"boundary 4"| T["Trello test board"]
    T --> R["Save the card ID in the delivery record"]
```

The boundary numbers match the table below. Only the LLM box is AI. Python does the other steps, except the approval, which a person does.

## Trust boundaries

A trust boundary is a point where data moves between two systems and must be checked.

| Boundary | What could go wrong | How GuestPulse controls it |
|---|---|---|
| 1. CSV to Python | Missing fields, wrong types, another hotel's reviews | Python checks every field and stops invalid reviews |
| 2. Python to the LLM | Personal details leave the computer. A review contains text that tries to give the LLM instructions. | Python removes contact details and room numbers, and a person approves each text. Only the two review texts are sent, marked as data. |
| 3. LLM to Python | Invented complaints, unknown categories, broken JSON | Python checks the format, the category and that each quote appears in the review. One error rejects the whole answer. |
| 4. Python to Trello | Wrong list, duplicate cards, a card that may or may not exist after a timeout | Python uses only approved list IDs, gives each card a unique key and searches the board before sending again |

API keys stay in a local `.env` file. They are never written to logs, examples or this repository.

## Scope

**In scope**

- One hotel: The Park Grand London Paddington
- One input file, read from the local computer
- One LLM task
- One private Trello test board
- Clear error messages for invalid data, failed requests and duplicate reviews
- A local web app to run GuestPulse without the terminal (added 17 December 2026)

**Out of scope**

- Agents, MCP and RAG
- Live scraping or a live connection to Booking.com
- More than one hotel
- Replies to guests
- Assigning cards to named staff
- Dashboards, and putting the web app online (it runs on the local computer only)
- A real hotel's Trello board

## Success criteria

These targets were set on Day 1, before any code was written. The results are added after testing.

| Goal | How it is measured | Target | Result |
|---|---|---|---|
| Correct categories | 30 reviews are labelled by hand before the LLM sees them. A review counts as correct only when the LLM finds exactly the same categories. | At least 26 of 30 | **18 of 30 (official result, run 1), target not met.** A second run after the repeated-category change also scored 18 of 30. It is reported separately and does not replace the official result. Safety checks held: no invented quotes, every review without a complaint recognised. See [evidence/day4_2026-12-16_evaluation.md](evidence/day4_2026-12-16_evaluation.md). |
| Failures are handled | The six failure cases below are tested | 6 of 6 handled, and no invalid card in Trello | **6 of 6 handled** in automated tests and dry runs. All 15 cards sent so far were valid. See [evidence/day4_2026-12-16_failure_tests_and_dry_run.md](evidence/day4_2026-12-16_failure_tests_and_dry_run.md). |
| No duplicates | The same reviews are run twice | 0 new cards in the second run | Passed on 15 reviews (4 made-up, 11 real): 0 new cards, 0 tokens. See [evidence/day5_2026-12-17_rehearsal_and_time.md](evidence/day5_2026-12-17_rehearsal_and_time.md). |
| Traceable cards | Every delivered card is checked | All cards have a review ID and a confirmed Trello card ID | Passed on the 15 cards so far: each was found on the Trello board with its delivery key |
| Time saved | Minutes to sort 10 reviews by hand, compared with GuestPulse plus a person checking the result | No target. The difference is reported, even if GuestPulse is slower. | In progress: the GuestPulse run took 20 seconds for 10 reviews. The owner's time by hand and the time to check the cards will be added. |

A failed LLM call or a rejected LLM answer counts as incorrect. The 30 test reviews are not used to improve the prompt.

**The six failure cases**

| Case | Expected result |
|---|---|
| A required field is missing | `INPUT_REQUIRED`, no LLM call, no card |
| A field has the wrong type, for example the score is "poor" | `INPUT_TYPE`, no LLM call, no card |
| The LLM answer is not valid JSON | `LLM_JSON`, no card |
| The LLM answer misses a required field | `LLM_SCHEMA`, no card |
| Trello does not answer | `DELIVERY_UNKNOWN`, search the board before sending again |
| The same review is sent twice | `DUPLICATE`, no new card |

## Setup

Tested on Windows with Git Bash and Python 3.14.

1. Create and activate a virtual environment in the project folder:

   ```bash
   python -m venv .venv
   source .venv/Scripts/activate
   ```

   On macOS or Linux, use `source .venv/bin/activate` instead.

2. Install the packages:

   ```bash
   python -m pip install -r requirements.txt
   ```

3. Create your own settings file and fill in the values:

   ```bash
   cp .env.example .env
   ```

   `.env.example` explains each value. Never commit `.env`.

4. Trello: create a private test board with seven lists named exactly Security, Maintenance, Housekeeping, Reception, Food and Beverage, Management and Manual Review. Then create an API key and token on the Trello Power-Up admin page.

## How to run

### Web app

The easiest way to run GuestPulse. It opens in the browser on your own computer:

```bash
streamlit run app.py
```

Then open <http://localhost:8501/>. This address works only on the computer that runs the app. GuestPulse is not hosted online.

![GuestPulse web app, ready for a practice run](evidence/day5_2026-12-18_web_app.png)

1. Choose sample data, or upload a review CSV.
   Sample data includes its booking system export. With your own files, add the export next to the reviews (optional), so cards show the guest's name and the exact room.
2. Python removes emails, phones and room numbers and scans every review for names, health details and private occasions. Only the flagged reviews are shown; they stay on the computer unless you send them.
3. Press one button to approve the rest and run, in Test mode (free) or Live mode. A live panel shows each review going through privacy, the AI, Python's checks, the team and priority, and Trello.

The app calls the same `run()` as the command line, so every check, the duplicate control and the run lock work the same way. Uploaded files and the approval sheet are saved in `data/app/`, which stays private.

The cards on the private Trello test board, 18 December 2026:

![Trello test board with cards in each team's list](evidence/day5_2026-12-18_trello_board.png)

### Command line

Run all tests. They use made-up data and a fake Trello, so they make no internet calls:

```bash
python -m pytest
```

Check the Trello connection by sending one made-up card to the Security list:

```bash
python -m src.trello_client --test-card
```

Each run creates a new test card, so run it only once.

Run the full flow (CSV, checks, privacy cleaning, LLM, answer check, Trello) with made-up reviews. It uses a fake LLM and a fake Trello, so it makes no internet calls and costs no tokens:

```bash
python -m src.integration --input examples/input_valid.csv --dry-run
```

Test the prompt on 17 made-up reviews with known answers. This calls OpenAI and costs about 10,000 tokens:

```bash
python -m src.prompt_check --model gpt-5.4-mini --cases examples/prompt_test_cases.json
```

Create the 18 labels on the test board (4 priorities, 13 categories, `Room unknown`). Do this once; running it again creates nothing:

```bash
python -m src.trello_client --setup-labels
```

Run with real OpenAI and the Trello test board. Only reviews marked `yes` in the approval sheet are sent:

```bash
python -m src.integration --input examples/input_valid.csv --test-board --approval examples/approval_examples.csv
```

Run with a booking system export, so cards show the guest's name and the exact room (made-up data):

```bash
python -m src.integration --input examples/input_room_example.csv --rooms examples/booking_system_rooms.csv --test-board --approval examples/approval_room_example.csv
```

A live run keeps a private delivery record in `data/delivery_record.json`, so running the same reviews again creates no new cards and makes no LLM calls. Results: [evidence/day3_2026-12-16_live_runs.md](evidence/day3_2026-12-16_live_runs.md).

## File map

| Path | Content |
|---|---|
| `README.md` | This page |
| `contracts.md` | Input, LLM and output contracts, categories and error codes |
| `agents.md` | Instructions for the coding agent |
| `decisions.md` | Decision log |
| `app.py` | The web app: upload, approve, run, see the results |
| `.streamlit/config.toml` | The web app's colours |
| `src/input_validation.py` | Loads the CSV, checks every row, creates `review_id` |
| `src/privacy.py` | Removes contact details and room numbers, and creates the approval sheet |
| `src/llm_transform.py` | The prompt and the LLM call, plus a fake LLM for tests |
| `src/output_validation.py` | Checks the LLM answer, chooses the list and priority, builds the cards |
| `src/room_details.py` | Finds the room number, room type and stay for the card (never sent to the LLM) |
| `src/trello_client.py` | Checks cards and sends them to Trello, or to a fake Trello in tests |
| `src/delivery_record.py` | Remembers every sent card, so a second run creates no new cards |
| `src/integration.py` | Runs the full flow from CSV to Trello |
| `src/prompt_check.py` | Tests the prompt on made-up reviews with known answers |
| `src/evaluate.py` | Measures accuracy on the 30 hand-labelled reviews |
| `tests/` | Automated tests |
| `examples/` | Made-up inputs, their approval sheets, a made-up booking system export, prompt test cases, one real LLM answer and one real Trello result |
| `live-demo/` | The project presentation as a PDF. All reviews, guest names and booking data in it are made up |
| `evidence/` | Results of test runs, prompt tests and token use, and screenshots of the web app and the Trello board, without private data |
| `requirements.txt` | Python packages with exact versions |
| `.env.example` | Names of the settings, without values |

## About the data

| Item | Value |
|---|---|
| Dataset | [515K Hotel Reviews Data in Europe](https://www.kaggle.com/datasets/jiashenliu/515k-hotel-reviews-data-in-europe) |
| Author | Jiashen Liu |
| Published on | Kaggle |
| Original platform | Booking.com |
| License listed on Kaggle | CC0: Public Domain, checked on 14 December 2026 |
| Reviews for this hotel | 1,770, written between August 2015 and August 2017 |

The dataset is used for education. The license does not remove the guests' right to privacy, so personal details are removed before any review is sent to the LLM.

This is a student project. The hotel is a case study, not a client. The reviews are old, so a card asks a team to check a reported problem. It does not claim that the problem still exists.

The real reviews are not included in this repository. All examples are made up.
