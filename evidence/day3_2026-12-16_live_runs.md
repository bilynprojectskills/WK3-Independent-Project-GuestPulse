# Day 3 evidence: live runs on the Trello test board

Date: 16 December 2026

Real OpenAI (`gpt-5.4-mini`) and the real Trello test board. This file contains no real review text, keys or tokens. For the real review, only codes, categories, lists and card IDs are shown.

Before these runs, the board held 1 card: the Day 2 connection test card.

## 1. Made-up reviews

Approval sheet: [examples/approval_examples.csv](../examples/approval_examples.csv) (3 made-up reviews, all approved).

```bash
python -m src.integration --input examples/input_valid.csv --test-board --approval examples/approval_examples.csv
```

```
Mode: TEST BOARD (real OpenAI and Trello)

  row 2 | DELIVERED | cards: cleanliness -> Housekeeping, climate -> Maintenance
  row 3 | DELIVERED | cards: room_size -> Management
  row 4 | NO_ACTION | no complaint found

Reviews checked : 3
Input problems  : 0
Sent to the LLM : 3
Cards delivered : 3 (new in this run)
Tokens used     : 1722
```

Each card was read back from Trello afterwards:

| Card ID | List | Title |
|---|---|---|
| `6b228431595619ec37bcc006` | Housekeeping | `[DEMO][Medium] Investigate: cleanliness` |
| `6b228432c2fa96fc393fa581` | Maintenance | `[DEMO][High] Investigate: climate` |
| `6b2284347b9fac0f221a1672` | Management | `[DEMO][Low] Investigate: room_size` |

The full request and Trello's answer for row 2 are in [examples/output_record.json](../examples/output_record.json). The climate card has the same delivery key as the valid example in `contracts.md`.

## 2. The same run again: no new cards

```
  row 2 | DUPLICATE | already finished in an earlier run, no LLM call, no new card
  row 3 | DUPLICATE | already finished in an earlier run, no LLM call, no new card
  row 4 | DUPLICATE | already finished in an earlier run, no LLM call, no new card

Sent to the LLM : 0
Cards delivered : 0 (new in this run)
Tokens used     : 0
```

The board still held 4 cards.

## 3. One approved real review, end to end

Source: `ParkGrand_100.csv` (private, kept outside this repository), row 2. The review was privacy-cleaned and approved by the owner in the private approval sheet before it was sent.

```bash
python -m src.integration --input "../Project System Contracts and AI Integration/ParkGrand_100.csv" --limit 1 --test-board
```

```
Mode: TEST BOARD (real OpenAI and Trello)

  row 2 | DELIVERED | cards: room_condition -> Maintenance, room_size -> Management

Reviews checked : 1
Input problems  : 0
Sent to the LLM : 1
Cards delivered : 2 (new in this run)
Tokens used     : 600
```

| Card ID | List | Title | Delivery key on the card |
|---|---|---|---|
| `6b22845028484987f5697775` | Maintenance | `[DEMO][Medium] Investigate: room_condition` | Yes |
| `6b228451686ba73f3b02e322` | Management | `[DEMO][Low] Investigate: room_size` | Yes |

The two categories match the review when it is read by a person: one complaint about missing room equipment, one about a small room.

A second run of the same review returned `DUPLICATE`, with 0 new cards and 0 tokens.

## 4. Board after all runs

6 cards: 1 Day 2 test card, 3 from the made-up reviews, 2 from the real review. No card was sent twice.
