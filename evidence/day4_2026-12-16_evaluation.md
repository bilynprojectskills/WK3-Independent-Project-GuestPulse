# Day 4 evidence: evaluation on 30 hand-labelled reviews

Date: 16 December 2026

This file contains no review text. Reviews are named by their record number in the private labels file `data/GuestPulse-30.csv`.

## 1. Method

- The owner labelled the 30 reviews by hand before any LLM answer was seen. 20 labels were written by the owner. The 10 empty cells were filled with `none` on the coding agent's suggestion and confirmed by the owner (see `decisions.md`).
- The 30 reviews were privacy-cleaned and all 30 were approved by the owner.
- The prompt was not changed using these reviews.
- A review counts as correct only when the LLM finds exactly the owner's categories and Python accepts the answer. A rejected answer counts as incorrect.
- Only the LLM step was tested. No Trello cards were created.

```bash
python -m src.evaluate --make-sheet   # approval sheet, no LLM call
python -m src.evaluate                # the evaluation, uses tokens
```

## 2. Result of run 1 (the official result)

Run 1 is the official result. Any run made after a change is reported separately and does not replace it.

| | Value |
|---|---|
| Model | `gpt-5.4-mini` |
| Correct | **18 of 30** |
| Target (set on Day 1) | At least 26 of 30 |
| Target met | **No** |
| Tokens | 18,668 (622 per review) |

## 3. Every review in run 1

| Record | Owner's categories | LLM's categories | Result | Kind of miss |
|---|---|---|---|---|
| 2932 | climate, noise, other | noise, other, room_condition | MISS | Different category |
| 2495 | room_size | (rejected) | MISS | `LLM_SCHEMA`: room_size twice |
| 2873 | none | none | OK | |
| 3698 | none | none | OK | |
| 3215 | none | none | OK | |
| 2833 | none | none | OK | |
| 2079 | noise, room_condition, room_size | same | OK | |
| 2561 | climate, room_size | same | OK | |
| 2714 | breakfast, check_in, cleanliness, plumbing, room_size, security | (rejected) | MISS | `LLM_SCHEMA`: room_size twice |
| 3641 | none | none | OK | |
| 2536 | noise, room_condition | same | OK | |
| 3554 | cleanliness | other | MISS | Different category |
| 2462 | plumbing, room_size | same | OK | |
| 3237 | room_condition, room_size | same | OK | |
| 2593 | billing, cleanliness, climate | billing, breakfast, cleanliness, climate | MISS | One extra category |
| 2118 | plumbing, room_size, staff_service, wifi_tv | same | OK | |
| 2246 | breakfast, check_in, climate | check_in, climate | MISS | One category missing |
| 2038 | noise, other | (rejected) | MISS | `LLM_SCHEMA`: noise twice |
| 2523 | noise | (rejected) | MISS | `LLM_SCHEMA`: noise twice |
| 2431 | breakfast, wifi_tv | same | OK | |
| 2950 | none | none | OK | |
| 2434 | other | room_condition | MISS | Different category |
| 2576 | none | none | OK | |
| 2325 | other | other, room_condition | MISS | One extra category |
| 2306 | check_in, room_size | room_size | MISS | One category missing |
| 2124 | climate, plumbing, room_size | same | OK | |
| 3196 | none | other | MISS | One extra category |
| 3038 | billing | same | OK | |
| 3098 | none | none | OK | |
| 3570 | none | none | OK | |

## 4. What the misses in run 1 show

| Kind of miss | Reviews | What it means |
|---|---|---|
| Category repeated, whole answer rejected | 4 | The LLM listed one category twice when the guest wrote about the same problem twice. The contract says to reject the answer, so these reviews got no result at all. The 4 reviews were sent again (2,702 tokens) to read the rejection message: each time, a category appeared twice. |
| Owner and LLM chose differently | 8 | All 10 reviews with no complaint were correct. The misses are reviews where the category is a judgment call, for example a complaint that could be `other` or `room_condition`. |

What went well: no invented quotes (`LLM_EVIDENCE` 0), no broken answers (`LLM_JSON` 0), and every review without a complaint was recognised.

## 5. Run 2: repeated categories merged

After run 1, the owner changed the contract: a repeated category is no longer a reason to reject the whole answer. Python checks every complaint, then keeps the first of each category. This decision was open before the evaluation, and the prompt did not change. The change was made after seeing run 1, so run 2 is reported separately. The official result stays run 1.

| | Run 1 | Run 2 |
|---|---|---|
| Correct | 18 of 30 | **18 of 30** |
| Answers rejected (`LLM_SCHEMA`) | 4 | **0** |
| Tokens | 18,668 | 18,661 |

Reviews whose result changed between the two runs:

| Record | Run 1 | Run 2 |
|---|---|---|
| 2495 | MISS (rejected) | OK |
| 2593 | MISS | OK |
| 3196 | MISS | OK |
| 2118 | OK | MISS (one extra category) |
| 2124 | OK | MISS (one category different) |
| 3038 | OK | MISS (one category different) |

## 6. Conclusion

- The target of 26 of 30 was not met. The official result is run 1: 18 of 30. Run 2, made after a change and reported separately, also scored 18 of 30.
- Merging removed every rejected answer, so reviews with a repeated complaint now get their cards.
- The LLM does not always give the same answer: 6 of 30 reviews changed between two runs with the same prompt. Most of these are judgment calls between close categories, for example `room_condition` or `other`.
- Safety checks held in both runs: no invented quotes, no broken answers, and every review without a complaint was recognised.
- This is why every card asks the team to investigate: a person checks the category. A next step would be clearer category definitions written before a new, separate test set is labelled. The 30 reviews here were not used to change the prompt.
