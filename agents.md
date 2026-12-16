# Instructions for the coding agent

Read this file, `README.md`, `contracts.md` and `decisions.md` before you change anything.

This file guides a coding agent that helps to build the project. The product itself is not an agent.

## 1. Project purpose

GuestPulse reads hotel reviews from a CSV file, uses one LLM call per review to list the complaints, and creates Trello cards for the right hotel team.

The project owner is a student with a brief coding background. The owner must be able to understand and explain every step.

## 2. Active scope

Build these parts in this order. Do not start a part before the previous one works.

1. Load the CSV and check the input
2. Trello client, first as a mock (a fake Trello that makes no real calls)
3. Privacy cleaning and the approval step
4. LLM call
5. Check the LLM answer
6. Routing, delivery record and duplicate control
7. Real Trello test board
8. Tests for the failure cases

**The LLM does:** choose the category and copy the guest's exact words.

**Python does:** IDs, dates, scores, checks, routing, priorities, duplicates and delivery. Never move this work to the LLM.

## 3. System contracts

`contracts.md` is the only source for fields, types, categories, routing, error codes and rejection rules. Do not copy these rules into other documents.

- Use the error codes exactly as written there.
- If the code and the contract disagree, stop and ask the owner.
- Do not change a contract without the owner's approval. Record approved changes in `decisions.md`.

## 4. Repository map

| Path | Content | State |
|---|---|---|
| `README.md` | Problem, flow, scope, success criteria | Exists |
| `contracts.md` | Input, LLM and output contracts | Exists |
| `agents.md` | This file | Exists |
| `decisions.md` | Decision log | Exists |
| `.gitignore` | Files that stay private | Exists |
| `src/input_validation.py` | Load the CSV, check the fields, create `review_id` | Exists |
| `src/privacy.py` | Remove contact details and room numbers, check approval | Exists |
| `src/llm_transform.py` | Prompt and LLM call | Exists |
| `src/output_validation.py` | Check the LLM answer and the planned cards | Exists |
| `src/trello_client.py` | Mock and real Trello client | Exists |
| `src/delivery_record.py` | Delivery record and duplicate control | Exists |
| `src/integration.py` | Runs the full flow | Exists |
| `src/prompt_check.py` | Tests the prompt on made-up reviews with known answers | Exists |
| `src/evaluate.py` | Accuracy test on the 30 hand-labelled reviews | Exists |
| `tests/` | Offline tests | Exists |
| `examples/` | Made-up examples | Exists (input files, approval sheet, prompt test cases, one LLM answer, one Trello result) |
| `evidence/` | Results of successful and failed runs, without private data | Exists |
| `requirements.txt` | Python packages | Exists |
| `.env.example` | Names of environment variables, without values | Exists |
| `data/` | Real reviews and the hand-written labels. Private, ignored by git. | Exists |

Update the State column when a file is created.

## 5. Commands

Do not say that a command works until you have run it.

Verified on 15 December 2026: setup, `python -m pytest` and `python -m src.trello_client --test-card`. Verified on 16 December 2026: the `--dry-run` command below, and `--test-board` with the made-up examples and with one approved real review.

Set up in Git Bash:

```bash
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt
```

Run the tests:

```bash
python -m pytest
```

Check the Trello connection with one made-up card. Each run creates a new card, so ask the owner first:

```bash
python -m src.trello_client --test-card
```

Run with made-up data and no real calls:

```bash
python -m src.integration --input examples/input_valid.csv --dry-run
```

Run with real reviews and the Trello test board:

```bash
python -m src.integration --input data/ParkGrand_100.csv --limit 5 --test-board
```

- `--dry-run` uses a mock LLM and a mock Trello. It must make no external calls.
- If neither `--dry-run` nor `--test-board` is given, use `--dry-run`.
- Tests always use mocks.
- Ask the owner before every run with `--test-board`.

## 6. Definition of done

A part is done when:

- it follows `contracts.md`
- its tests pass, and the output was shown to the owner
- the owner has seen a plain explanation of what it does

The project is done when:

- one approved real review goes from the CSV to a Trello card with a confirmed card ID
- the six failure cases in `README.md` are handled
- a second run of the same reviews creates no new cards
- the success criteria in `README.md` have real results
- `examples/` and `evidence/` contain the required files
- the setup works in a new, clean environment

## 7. Secrets and private data

Environment variables:

- `OPENAI_API_KEY`
- `OPENAI_MODEL`
- `TRELLO_API_KEY`
- `TRELLO_TOKEN`
- `TRELLO_BOARD_ID`
- `TRELLO_LIST_IDS_JSON`

Rules:

- Keep the values only in the local `.env` file. Do not open, print or copy that file.
- Never put a key or token in code, logs, examples, error messages or web addresses.
- Never put real review text in documents, tests, examples, logs or evidence. Use made-up text.
- Never send a review to the LLM without privacy cleaning and the owner's approval.
- Never commit the CSV files with real reviews.

## 8. Rules for changing files

- Change only the files that the current step needs.
- Say which files you will create or change, and wait for a yes.
- Never change the original CSV files.
- Never delete or change cards on the Trello board.
- When the behaviour changes, update the tests and the documents in the same step.
- Do not add a Python package without asking.
- Never commit, push or open a pull request without the owner's permission.
- Do not add AI attribution lines to commits or pull requests.

## 9. How to work with the owner

- Do one small step at a time. Then stop and explain it in plain words.
- Write simple code: short functions, clear names and plain loops. Add comments that explain why.
- Choose a well-known library over a clever solution of your own.
- If a test fails, show the real output. Do not hide it or weaken the test.
- Do not write the 30 evaluation labels. The owner does this by hand.
- Do not use the 30 evaluation reviews to write or improve the prompt.

## 10. Out of scope

Do not build or add:

- Agents, MCP or RAG
- Live scraping or a live connection to Booking.com
- More than one hotel
- Replies to guests
- Assigning cards to named staff
- Dashboards or a user interface
- Any destination other than the Trello test board
- Model training
