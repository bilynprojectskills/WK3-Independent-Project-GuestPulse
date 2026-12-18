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
| `app.py` | Local web app: collects the inputs and calls `run()` | Exists |
| `src/input_validation.py` | Load the CSV, check the fields, create `review_id` | Exists |
| `src/privacy.py` | Remove contact details and room numbers, check approval | Exists |
| `src/llm_transform.py` | Prompt and LLM call | Exists |
| `src/output_validation.py` | Check the LLM answer and the planned cards | Exists |
| `src/room_details.py` | Guest name, room number, room type and stay for the card | Exists |
| `src/trello_client.py` | Mock and real Trello client | Exists |
| `src/delivery_record.py` | Delivery record and duplicate control | Exists |
| `src/integration.py` | Runs the full flow | Exists |
| `src/prompt_check.py` | Tests the prompt on made-up reviews with known answers | Exists |
| `src/evaluate.py` | Accuracy test on the 30 hand-labelled reviews | Exists |
| `tests/` | Offline tests | Exists |
| `examples/` | Made-up examples | Exists (input files, approval sheets, booking system export, prompt test cases, one LLM answer, one Trello result, live demo file `demo_live.csv` with its approval sheet) |
| `live-demo/` | The project presentation as a PDF | Exists |
| `evidence/` | Results of successful and failed runs, without private data | Exists |
| `requirements.txt` | Python packages | Exists |
| `.env.example` | Names of environment variables, without values | Exists |
| `data/` | Real reviews and the hand-written labels. Private, ignored by git. | Exists |

Update the State column when a file is created.

## 5. Commands

Do not say that a command works until you have run it.

Verified on 15 December 2026: setup, `python -m pytest` and `python -m src.trello_client --test-card`. Verified on 16 December 2026: the `--dry-run` command below, and `--test-board` with the made-up examples and with one approved real review. Verified on 17 December 2026: `--setup-labels`, `--test-board` with labels, due date and checklist, and `--rooms` with the made-up booking system export.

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

Create the labels on the test board. Run once; a second run creates nothing:

```bash
python -m src.trello_client --setup-labels
```

Start the local web app:

```bash
streamlit run app.py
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
- Guest names and room numbers go only on the cards of the private board. Never send them to the LLM, and never put real ones in logs, evidence, tests or examples.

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
- Dashboards, or putting the web app online. A local web app (`app.py`) is in scope since 17 December 2026.
- Any destination other than the Trello test board
- Model training

## 11. Lessons learned (Day 3 to Day 5)

These come from real runs. Follow them in later work.

- **The LLM does not give the same answer every time.** With the same prompt, 6 of 30 reviews changed result between two runs. Run the prompt test cases at least twice before saying a prompt change works.
- **A shorter prompt can lose a rule without anyone noticing.** Shortening the prompt dropped "water on the floor with no danger is plumbing". Every rule in the prompt needs at least one test case in `examples/prompt_test_cases.json`.
- **Reject only what is unsafe.** Rejecting a whole answer because a category appeared twice lost 4 of 30 reviews. A repeat is now merged. An invented quote is still rejected, because that one is unsafe.
- **Python can prove the quote, not the category.** No answer had an invented quote, but in run 1 the LLM chose different categories from the owner's labels for 8 of 30 reviews. That is why every card asks a person to investigate.
- **Keep the official result.** The first evaluation run is the official result. A run made after a change is reported separately. Do not re-run to look for a better score.
- **A timeout does not mean no card.** Trello may create the card and still time out. Search the board for the delivery key before sending again.
- **Save the plan before sending.** Saving the planned cards before the first send means a restart sends only the missing cards and does not ask the LLM again.
- **Only one live run at a time.** Two runs that write the same delivery record can overwrite each other's results. A live run now holds `data/run.lock`. Work in one editor window only.
- **Check that secrets are safe before the repository is public.** Check the whole git history, not only the current files. Read `.env` only with a script that prints counts, never values.

