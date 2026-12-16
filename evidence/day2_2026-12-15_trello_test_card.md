# Day 2 evidence: Trello test card

Date: 15 December 2026

This file contains no keys, tokens or real review text. The card is made up.

## 1. Connection check (read-only)

A read-only request listed the lists on the private test board `GuestPulse Test`.

| Check | Result |
|---|---|
| Trello answer | `200` (key and token accepted) |
| Lists found | All seven from the contract: Security, Maintenance, Housekeeping, Reception, Food and Beverage, Management, Manual Review |
| Missing or misspelled lists | none |

The list IDs are stored in `.env` as `TRELLO_LIST_IDS_JSON`. Cards can only go to these seven lists.

## 2. Sending one test card

Command, run once by the owner:

```bash
python -m src.trello_client --test-card
```

Output:

```
Status : DELIVERED
Card ID: 6b215499303d27933f4a657f
Message: card created
```

Card that was sent:

```json
{
  "idList": "<ID of the Security list>",
  "name": "[DEMO][High] Investigate: security",
  "desc": "TEST CARD, made-up data, not a real review.\nPurpose: check that GuestPulse can create a card on the test board.\nDelivery key: day2-test:security"
}
```

`send_card` reports `DELIVERED` only because Trello returned a card ID and the same list ID that was requested.

Screenshot of the terminal: `evidence/day2_2026-12-15_trello_card.png`

## 3. Read-back check (read-only)

The card was then requested from Trello by its ID.

| Check | Result |
|---|---|
| Trello answer | `200` |
| List | Security |
| Title | `[DEMO][High] Investigate: security` |
| Description | Starts with "TEST CARD, made-up data, not a real review." |
| Delivery key in description | yes, `day2-test:security` |
| On the test board | yes |
| Archived | no |
| Cards on the board in total | 1 (no accidental duplicates) |

## What this shows

- The destination system works without the LLM.
- Credentials are read from `.env` and sent in a request header, never in the web address or the output.
- A card counts as delivered only with a card ID from Trello, confirmed by reading the card back.

## Known limit

There is no delivery record yet, so running `--test-card` again would create a second test card. Duplicate control against delivered cards is planned for Thursday.

*Update, 16 December 2026: the delivery record was built on Day 3, see [day3_2026-12-16_live_runs.md](day3_2026-12-16_live_runs.md). The `--test-card` check itself is still not recorded, so it should be run only once.*
