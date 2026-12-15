# Day 2 evidence: input checks

Date: 15 December 2026

This file contains no review text, keys or tokens. Only counts and codes are shown.

## 1. Automated tests

Command, run from `project-1` with the virtual environment active:

```bash
python -m pytest -q
```

Result:

```
........................                                                 [100%]
24 passed in 0.21s
```

| Test file | Tests | What they check |
|---|---|---|
| `tests/test_input_validation.py` | 11 | Valid and invalid examples, missing column, placeholders, `review_id`, no review text in messages |
| `tests/test_trello_client.py` | 13 | Card checks and every delivery failure, using the fake Trello |

## 2. Invalid input examples

Source: `examples/input_invalid.csv` (made-up reviews). Each row gets the code in its `expected_code` column.

| Row | Problem | Result |
|---|---|---|
| 2 | Date missing | `INPUT_REQUIRED` |
| 3 | Score is "poor" | `INPUT_TYPE` |
| 4 | Score is 11 | `INPUT_TYPE` |
| 5 | Date is 30 February | `INPUT_TYPE` |
| 6 | Both review texts are placeholders | `INPUT_REQUIRED` |
| 7 | Another hotel | `SKIPPED_HOTEL` |
| 8 | A normal review | accepted |
| 9 | Same review as row 8 | `DUPLICATE` |

Row numbers count the header as row 1, as in Excel.

Example message: `INPUT_TYPE: Reviewer_Score must be a number from 0 to 10, got "poor"`

## 3. Real data

The checker was run read-only on the private data files. They are not in this repository.

| File | Rows | Accepted | Problems | Extra check |
|---|---|---|---|---|
| `ParkGrand_all.csv` | 1,770 | 1,770 | none | n/a |
| `ParkGrand_100.csv` | 100 | 100 | none | 100 of 100 `review_id` values equal the Day 1 notebook |
| `Hotel_Reviews.csv` (full Kaggle file) | 515,738 | 1,770 | 513,968 `SKIPPED_HOTEL` | Same 1,770 IDs as `ParkGrand_all.csv`. Took 8.4 seconds. |

## What this shows

- Invalid reviews are stopped before any LLM or Trello call.
- No real review of the hotel is wrongly rejected.
- The `review_id` is stable, so a card can always be traced back to its review.
- The hotel filter finds exactly this hotel among similarly named Park Grand hotels.
