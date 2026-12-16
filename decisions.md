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
| Evaluation result | 18 of 30, target of 26 not met. 4 misses are answers rejected for a repeated category. | Recorded |
| Evaluation run 2 | After the merge change: 18 of 30, 0 rejected answers. 6 reviews changed result between runs. Both runs reported; no further re-runs to look for a better score. | Recorded |
