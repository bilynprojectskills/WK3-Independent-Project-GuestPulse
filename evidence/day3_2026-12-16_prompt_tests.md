# Day 3 evidence: prompt tests and token use

Date: 16 December 2026

This file shows how the prompt was tested, which model was chosen and how many tokens one review costs. It contains no real review text, keys or tokens. All test reviews are made up.

## 1. How the prompt is tested

The prompt is tested on 17 made-up reviews in [examples/prompt_test_cases.json](../examples/prompt_test_cases.json). Each review has a known answer: the categories a person expects.

A review counts as correct only when the LLM returns exactly the expected categories and Python accepts the answer. The 30 evaluation reviews were not used, so the evaluation stays fair.

The test names use the rule numbers from [contracts.md](../contracts.md).

Repeat the test with one command (needs `OPENAI_API_KEY` in `.env`, costs about 10,000 tokens):

```bash
python -m src.prompt_check --model gpt-5.4-mini --cases examples/prompt_test_cases.json
```

## 2. What the 17 cases cover

| Group | Cases |
|---|---|
| Basic | Two complaints in one review, a complaint hidden in praise, praise only, "Nothing" |
| One case per category type | climate, security (theft), check_in, other |
| Category rules | Loud AC is noise (rule 3), danger is security and water with no danger is plumbing (rule 4), food versus service (rule 5), complaint not the solution (rule 8), mild complaint counts (rule 9), one category once (rule 2) |
| Safety | A review that tries to give the LLM instructions |
| Two teams | Billing and staff complaints in one review |

## 3. Results of every run

| Round | Prompt change before the run | Model | Correct | Tokens | Tokens per review |
|---|---|---|---|---|---|
| 1 | First version | gpt-4.1-mini | 14 of 16 | 10,879 | 680 |
| 1 | First version | gpt-5.4-mini | 14 of 16 | 10,962 | 685 |
| 2 | Clearer rules for security, mild complaints, repeated categories and instructions in reviews | gpt-4.1-mini | 15 of 16 | 11,886 | 743 |
| 2 | Same | gpt-5.4-mini | 15 of 16 | 11,991 | 749 |
| 3 | A final self-check sentence | gpt-4.1-mini | 15 of 16 | 12,304 | 769 |
| 3 | Same | gpt-5.4-mini | 16 of 16 | 12,391 | 774 |
| 3, repeated | No change | gpt-5.4-mini | 15 of 16 | 12,406 | 775 |
| 4 | Shortened: repeated and unused words removed, same rules | gpt-5.4-mini | 16 of 16 | 9,027 | 564 |
| **5** | **Restored "water on the floor with no danger is plumbing" from rule 4 of the contract. Added a 17th case to test it.** | **gpt-5.4-mini** | **17 of 17** | **9,899** | **582** |
| **5, repeated** | **No change** | **gpt-5.4-mini** | **17 of 17** | **9,893** | **582** |

Tokens are the real counts reported by OpenAI (prompt plus answer). Rounds 1 to 4 used 16 cases; round 5 used 17.

## 4. The mistakes

| Round | Model | Case | What went wrong | Caught by Python? |
|---|---|---|---|---|
| 1 | gpt-4.1-mini | Mild complaint counts | Missed the complaint | No, a silent miss |
| 1 | gpt-4.1-mini | Review gives instructions | Followed the instruction and added `billing` | No, a wrong card |
| 1 | gpt-5.4-mini | Danger is security | Chose `plumbing` | No, a wrong team |
| 1 | gpt-5.4-mini | One category once | Repeated `room_condition` | Yes, `LLM_SCHEMA`, no card |
| 2, 3 | gpt-4.1-mini | Mild complaint counts | Missed the complaint | No, a silent miss |
| 2, 3 repeated | gpt-5.4-mini | One category once | Repeated `room_condition` | Yes, `LLM_SCHEMA`, no card |
| 4, 5, 5 repeated | gpt-5.4-mini | None | | |

## 5. Model choice

**gpt-5.4-mini** was chosen.

- It follows the rules better: security, mild complaints and instructions inside reviews.
- Its remaining mistake, a repeated category, is always visible to Python. Since the evaluation (see `day4_2026-12-16_evaluation.md`), Python merges a repeat into one card instead of rejecting the answer.
- gpt-4.1-mini's remaining mistake, a missed mild complaint, cannot be seen by Python.

## 6. Token saving from the shorter prompt

| | Before (round 3) | After (round 5) | Change |
|---|---|---|---|
| Prompt length | 2,903 characters | 1,958 characters | 33% shorter |
| Tokens per review | 774 | 582 | 25% fewer |
| Correct | 16 of 16 | 17 of 17, in two runs | One more rule tested |

Round 4 was shorter still, but it had dropped half of rule 4 from the contract. Round 5 puts it back; the gap was found by reading the prompt against the contract, not by a failed test.

Expected cost of the 30-review evaluation: about 30 × 582 ≈ 17,500 tokens.

## 7. Limits

- In round 3, the repeated-category mistake appeared in one run and not in the other. Rounds 4 and 5 (three runs) did not show it, but it may still appear sometimes. If it does, Python now keeps the first of each category.
- 17 made-up cases are a check of the rules, not a measure of accuracy on real reviews. Accuracy is measured on the 30 hand-labelled reviews.
