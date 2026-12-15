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
| Order of input checks | The hotel check runs first, so other hotels in the full Kaggle file are skipped, not reported as errors | Chosen while building. The owner can still change it. |
| Problems per row | The checker reports the first problem it finds in a row | Chosen while building. The owner can still change it. |
| Invalid example file | 8 rows: one per rejection rule, plus an original and its duplicate. An `expected_code` column holds the expected result. | Confirmed |
| Example file format | Input examples are CSV, because the input system is a CSV file. LLM and output examples will be JSON. | Confirmed |
| Trello connection | One made-up test card sent to the Security list and read back. Card ID `6b215499303d27933f4a657f`. | Done |
| Python environment | `.venv` inside `project-1`, Python 3.14.10, packages pinned in `requirements.txt` | Done |
