# Day 5 evidence: demo rehearsal and time saved

Date: 17 December 2026

This file contains no review text. Reviews are named by their row in the private file `data/ParkGrand_100.csv`.

## 1. Live run on 10 new reviews

Approved by the owner. Rows 2 to 14 of `ParkGrand_100.csv`, real OpenAI (`gpt-5.4-mini`) and the Trello test board.

```bash
python -m src.integration --input data/ParkGrand_100.csv --limit 13 --test-board
```

| Row | Result | Cards |
|---|---|---|
| 2 | `DUPLICATE` | none, delivered on 16 December |
| 3 | `NO_ACTION` | none |
| 4 | `DELIVERED` | room_size -> Management |
| 5 | `NO_ACTION` | none |
| 6 | `DELIVERED` | staff_service -> Management |
| 7 | `DELIVERED` | room_size -> Management |
| 8 | `PRIVACY_HOLD` | none, not approved |
| 9 | `DELIVERED` | check_in -> Reception, breakfast -> Food and Beverage |
| 10 | `NO_ACTION` | none |
| 11 | `DELIVERED` | room_size -> Management |
| 12 | `DELIVERED` | staff_service -> Management |
| 13 | `PRIVACY_HOLD` | none, not approved |
| 14 | `DELIVERED` | plumbing -> Maintenance |

| | Value |
|---|---|
| Reviews sent to the LLM | 10 |
| Cards created | 8 |
| Tokens | 5,982 (598 per review) |
| Run time | 20 seconds, measured from start to end of the command |

## 2. One review, two lists

Row 9 became two cards in two different lists:

| Category | List | Card ID |
|---|---|---|
| check_in | Reception | `6b23b305f38782dafdfe684e` |
| breakfast | Food and Beverage | `6b23b306bc77315c78ceceac` |

## 3. Repeated category merged, both quotes kept

On row 6 the LLM listed staff_service twice. Python checked both quotes, made one card and kept both quotes in it (`Guest also wrote`). Card `6b23b302499ee76417053708`. This is the change made on 17 December (see `decisions.md`).

## 4. Second run: no duplicates

The same command was run again straight away:

| | Value |
|---|---|
| Sent to the LLM | 0 |
| Cards created | 0 |
| Tokens | 0 |

## 5. Board check (read only)

The test board was read back after both runs:

- 14 cards on the board after the rehearsal: 1 Day 2 test card, 13 GuestPulse cards (16 after the check in section 6).
- All 13 card IDs in the delivery record were found on the board, each with its delivery key.

## 6. Complete cards: labels, due date, checklist

After the rehearsal, every new card was given a priority label, a category label, a due date and a checklist (see `decisions.md`).

```bash
python -m src.trello_client --setup-labels   # first time: 17 of 17 created; second time: 0
```

One made-up review (not real data) with two complaints was run live. 611 tokens.

| | Plumbing card | Billing card |
|---|---|---|
| Card ID | `6b23bd8d8f22e349b32adca6` | `6b23bd9016349f85b2abb2a9` |
| List | Maintenance | Management |
| Labels | `Priority: High` (red), `plumbing` | `Priority: Medium` (orange), `billing` |
| Due | 2026-12-18 17:00 (1 day) | 2026-12-20 17:00 (3 days) |
| Checklist | `Next steps`, 3 items | `Next steps`, 3 items |

All of this was read back from Trello, not only from GuestPulse's own log. A second run created 0 cards and used 0 tokens. 78 tests pass.

## 7. Room details on cards

Python adds the room number, room type and stay to each new card. The room number is still removed before the LLM.

Real data: in the private file `data/ParkGrand_100_rooms.csv` (the 100 development reviews plus the Kaggle `Tags` column), 96 of 100 reviews have a room type and 2 of 100 contain a room number written by the guest. No review has a booking link.

Live check with two made-up reviews and a made-up booking system export. 1,179 tokens.

```bash
python -m src.integration --input examples/input_room_example.csv --rooms examples/booking_system_rooms.csv --test-board --approval examples/approval_room_example.csv
```

| | Plumbing card | Climate card |
|---|---|---|
| Card ID | `6b23e9e7997dc9c1437f32e6` | `6b23e9eb4f9d41730d98d77a` |
| Room line | `Room: 215 (from the booking system)` | `Room: 308 (written by the guest)` |
| Room type | Deluxe Double Room | Compact Double Room |
| Stay | Leisure trip, Stayed 2 nights | Business trip, Stayed 1 night |
| Sent to the LLM | the text, no room number | `room [REMOVED]` |

Both cards were read back from Trello, with labels, due date and checklist. 84 tests pass.

## 8. Every list tested

One made-up review per list, each with room details from the made-up booking system export. 3,520 tokens for 6 reviews. A second run gave 6 `DUPLICATE`, 0 cards and 0 tokens.

```bash
python -m src.integration --input examples/input_all_lists.csv --rooms examples/booking_system_rooms.csv --approval examples/approval_all_lists.csv --test-board
```

| List | Category | Priority label | Due | Room | Card ID |
|---|---|---|---|---|---|
| Security | security | High (red) | 1 day | 512 | `6b23eb91b18203b9e5a3d82d` |
| Maintenance | plumbing | High (red) | 1 day | 215 | `6b23e9e7997dc9c1437f32e6` (section 7) |
| Housekeeping | cleanliness | Medium (orange) | 3 days | 207 | `6b23eb957634774dcef019fd` |
| Reception | check_in | Medium (orange) | 3 days | 318 | `6b23eb9a570171f6c5217bde` |
| Food and Beverage | breakfast | Medium (orange) | 3 days | 421 | `6b23eb9e96d7d7b3ba9e68c9` |
| Management | room_size | Low (green) | 7 days | 109 | `6b23eba268a0b85fbf2060a4` |
| Manual Review | other | Review (purple) | 2 days | 604 | `6b23eba6c2526f5ad6e254a6` |

Every card was read back from Trello: right list, 2 labels, due date, a 3-item checklist and the room lines. Every list and all four priorities are covered.

## 9. Room not known: escalated to Management

A made-up rehearsal review (a watch gone from the room, cold coffee at breakfast, no room number, no booking link) was run live. 605 tokens.

| List | Card | Labels | Due | Card ID |
|---|---|---|---|---|
| Security | Investigate: security | `Priority: High`, `security` | 1 day | `6b23ede78f3f4c640b991f53` |
| Food and Beverage | Investigate: breakfast | `Priority: Medium`, `breakfast` | 3 days | `6b23ede94b0009534b8559ca` |
| Management | Find the room: security | `Priority: High`, `Room unknown` | 1 day | `6b23edecfa21df55dedb9c6b` |

Breakfast does not need a room, so only security is listed on the Management card. The Management card has its own checklist, starting with "Find the booking". A second run gave `DUPLICATE`, 0 cards, 0 tokens. 90 tests pass.

## 10. Team card and Management card linked

Another made-up rehearsal review (a tablet gone from the room, burnt toast, no room) was run live after the linking was added. 605 tokens. Read back from Trello:

| Card | Card ID | Links | Comments |
|---|---|---|---|
| Security | `6b23f2556affe2057726bb77` | to the Management card | GuestPulse's first comment, asking Management to write the room here |
| Food and Beverage | `6b23f2586e2d4927434fe1ad` | none (breakfast needs no room) | none |
| Management, Find the room | `6b23f25b3ce3482f0122eb51` | back to the Security card | none |

A second run gave `DUPLICATE`. 93 tests pass.

## 11. Clean environment

The public files only (37 files, the same as on GitHub plus today's changes) were copied to a new, empty folder. No `.env`, no `data/`, no `.venv`.

| Step | Result |
|---|---|
| `python -m venv .venv` (Python 3.14.10) | OK |
| `pip install -r requirements.txt` | OK |
| `python -m pytest` | **78 passed** |
| `--dry-run` on `examples/input_valid.csv` | 3 cards, 1 `NO_ACTION`, 0 tokens |
| `--dry-run` on `examples/input_invalid.csv` | 7 input problems reported, 1 valid row sent |

The temporary folder was deleted afterwards. This run was made before the room details were added (78 tests then, 84 now), so it is repeated before the demo.

## 12. Guest name on cards

Requested by the owner on 17 December. Every card now has a `Guest:` line: the booking system's name first, then the review file's `Guest_Name`, else `not known`. All names below are made up.

Test mode (fake LLM, fake Trello, no cost), with `examples/booking_system_rooms.csv`:

| Input | Cards planned |
|---|---|
| `examples/demo_review.csv` (no reservation, `Guest_Name` in the file) | Security, Food and Beverage, and Management `Find the room`, all with `Guest: Daniel Brooks (from the review)` |
| `examples/input_all_lists.csv` (reservations R-1003 to R-1008) | 6 cards, each with the name and room from the booking system, for example `Guest: Ana Lopez (from the booking system)`, `Room: 512 (from the booking system)` |

Tests: 106 pass, including a test that the name never reaches the text sent to the LLM.

Live check on the test board: not done yet (asks the owner first).

## 13. Time saved

| | Minutes for 10 reviews |
|---|---|
| By hand (owner, rows 3 to 7, 9 to 12, 14) | to be added |
| GuestPulse run | 0.3 (20 seconds) |
| Owner checks the 8 cards | to be added |
