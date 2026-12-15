# WK3 Independent Project | GuestPulse

GuestPulse reads hotel guest reviews, finds the complaints and creates a Trello card for the team that should look into each one.

**Status:** Day 2. The input checks and the Trello connection work and are tested. The LLM step is not built yet.

## The problem

Hotels receive many written reviews. One review can contain praise and several complaints for different teams. Someone has to read each review, find the complaints and pass them on. Complaints are easy to miss, because guests also write them inside positive comments.

GuestPulse helps an operations manager answer one question:

> Which hotel team should investigate this complaint, and what did the guest actually write?

## Who uses it

| Person | What they get |
|---|---|
| Operations manager | A Trello board with complaints sorted by team and priority |
| Team lead, for example Housekeeping | A short card with the complaint, the guest's own words and the review date |

## The two systems

| | System | Role |
|---|---|---|
| Input | CSV file with Booking.com reviews from Kaggle | Gives the guest reviews |
| Output | Trello, through its API | Receives one card per complaint category |

Between them, an LLM does one task: it lists the complaints in a review, each with a category and the guest's exact words. Python does everything else, including checks, routing, priorities and duplicate control.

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

**Out of scope**

- Agents, MCP and RAG
- Live scraping or a live connection to Booking.com
- More than one hotel
- Replies to guests
- Assigning cards to named staff
- Dashboards
- A real hotel's Trello board

## Success criteria

These targets were set on Day 1, before any code was written. The results are added after testing.

| Goal | How it is measured | Target | Result |
|---|---|---|---|
| Correct categories | 30 reviews are labelled by hand before the LLM sees them. A review counts as correct only when the LLM finds exactly the same categories. | At least 26 of 30 | Not tested yet |
| Failures are handled | The six failure cases below are tested | 6 of 6 handled, and no invalid card in Trello | Not tested yet |
| No duplicates | The same reviews are run twice | 0 new cards in the second run | Not tested yet |
| Traceable cards | Every delivered card is checked | All cards have a review ID and a confirmed Trello card ID | Not tested yet |
| Time saved | Minutes to sort 10 reviews by hand, compared with GuestPulse plus a person checking the result | No target. The difference is reported, even if GuestPulse is slower. | Not tested yet |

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

Run all tests. They use made-up data and a fake Trello, so they make no internet calls:

```bash
python -m pytest
```

Check the Trello connection by sending one made-up card to the Security list:

```bash
python -m src.trello_client --test-card
```

Each run creates a new test card, so run it only once.

The full integration (CSV to LLM to Trello) is planned for Day 3.

## File map

| Path | Content |
|---|---|
| `README.md` | This page |
| `contracts.md` | Input, LLM and output contracts, categories and error codes |
| `agents.md` | Instructions for the coding agent |
| `decisions.md` | Decision log |
| `src/input_validation.py` | Loads the CSV, checks every row, creates `review_id` |
| `src/trello_client.py` | Checks cards and sends them to Trello, or to a fake Trello in tests |
| `tests/` | Automated tests |
| `examples/` | Made-up input examples |
| `evidence/` | Results of test runs, without private data |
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
