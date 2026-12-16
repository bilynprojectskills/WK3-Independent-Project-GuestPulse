# Day 4 evidence: full flow and tests

Date: 16 December 2026

This file shows the full flow (CSV, checks, privacy cleaning, LLM, answer check, Trello) running with made-up reviews, and the automated tests. It contains no real review text, keys or tokens.

## 1. Automated tests

Command, run from `project-1` with the virtual environment active:

```bash
python -m pytest
```

Result: **66 passed in 0.55s**. The tests use a fake LLM and a fake Trello, so they make no internet calls and cost no tokens.

| Test file | Tests | What they check |
|---|---|---|
| `tests/test_input_validation.py` | 11 | Valid and invalid rows, missing column, placeholders, `review_id` |
| `tests/test_trello_client.py` | 13 | Card checks and every delivery failure |
| `tests/test_privacy.py` | 7 | Emails, phone numbers and room numbers removed; only "yes" counts as approval |
| `tests/test_output_validation.py` | 14 | Every rejection rule for the LLM answer, merging a repeated category, routing and card format |
| `tests/test_llm_transform.py` | 5 | The prompt lists every category; only the two review texts are sent |
| `tests/test_integration.py` | 7 | The full flow, including a review without approval and a partly failed delivery |
| `tests/test_delivery_record.py` | 9 | A second run creates no cards and no LLM calls, the record survives a restart, only missing cards are sent again, a card created during a timeout is found on the board instead of sent twice, rejected cards are not retried |

## 2. The six failure cases

| Case | Expected result | Where it is shown |
|---|---|---|
| A required field is missing | `INPUT_REQUIRED` | Dry run below, row 2 |
| A field has the wrong type | `INPUT_TYPE` | Dry run below, rows 3, 4 and 5 |
| The LLM answer is not valid JSON | `LLM_JSON` | `tests/test_output_validation.py` |
| The LLM answer misses a required field | `LLM_SCHEMA` | `tests/test_output_validation.py` |
| Trello does not answer | `DELIVERY_UNKNOWN`, then the board is searched before sending again | `tests/test_trello_client.py`, `tests/test_delivery_record.py` |
| The same review is sent twice | `DUPLICATE` | Dry run below, row 9 (same file), and `tests/test_delivery_record.py` (second run) |

## 3. Dry run with valid reviews

```bash
python -m src.integration --input examples/input_valid.csv --dry-run
```

```
Mode: DRY RUN (fake LLM and fake Trello)

  row 2 | DELIVERED | cards: cleanliness -> Housekeeping, climate -> Maintenance
  row 3 | DELIVERED | cards: room_size -> Management
  row 4 | NO_ACTION | no complaint found

Reviews checked : 3
Input problems  : 0
Sent to the LLM : 3
Cards delivered : 3
Tokens used     : 0
```

One review with two complaints became two cards for two teams. The praise-only review created no card.

## 4. Dry run with invalid reviews

```bash
python -m src.integration --input examples/input_invalid.csv --dry-run
```

```
Mode: DRY RUN (fake LLM and fake Trello)

  row 2 | INPUT_REQUIRED | Review_Date is empty
  row 3 | INPUT_TYPE | Reviewer_Score must be a number from 0 to 10, got "poor"
  row 4 | INPUT_TYPE | Reviewer_Score must be a number from 0 to 10, got "11"
  row 5 | INPUT_TYPE | Review_Date must be a real date (month/day/year), got "2/30/2017"
  row 6 | INPUT_REQUIRED | both review texts are empty
  row 7 | SKIPPED_HOTEL | review belongs to another hotel
  row 9 | DUPLICATE | same review as an earlier row
  row 8 | DELIVERED | cards: plumbing -> Maintenance

Reviews checked : 8
Input problems  : 7
Sent to the LLM : 1
Cards delivered : 1
Tokens used     : 0
```

Seven invalid rows were stopped before the LLM, so they cost no tokens. Row 9 is listed before row 8 because input problems are printed first.

## 5. Board search on the real test board

Read-only check, no card created. The search for the delivery key of the Day 2 test card (`day2-test:security`) found card `6b215499303d27933f4a657f`. A search for a made-up key found nothing.

## 6. One real LLM answer

[examples/llm_response.json](../examples/llm_response.json) holds a real answer from gpt-5.4-mini for a made-up review, with the final prompt. Python accepted it.

## 7. Fresh install

Only the files that are in this repository were copied to a new, empty folder: no `.env`, no `data/`. Then:

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m pytest
.venv/Scripts/python -m src.integration --input examples/input_valid.csv --dry-run
```

Result: Python 3.14.10, all packages installed, **66 passed**, and the dry run created 3 cards on the fake Trello with 0 tokens. The project works from a clean copy without any keys.
