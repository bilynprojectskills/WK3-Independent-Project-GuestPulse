"""Test the prompt on made-up reviews with known answers.

Each case has the categories a person expects. A case is correct only when the
LLM finds exactly the same set of categories and the answer passes every check.

    python -m src.prompt_check --model gpt-4.1-mini

This calls OpenAI once per case, so it uses tokens.
"""

import argparse
import json
import os
from datetime import datetime

from src.llm_transform import OpenAILLM
from src.output_validation import check_llm_answer


def check_cases(cases, llm):
    results = []
    for case in cases:
        cleaned = {"negative_review": case["negative_review"], "positive_review": case["positive_review"]}
        answer_text, tokens, error = llm.extract(cleaned)
        if error is not None:
            status, found, message = "LLM_UNAVAILABLE", [], error
        else:
            checked = check_llm_answer(answer_text, [case["negative_review"], case["positive_review"]])
            status = checked["status"]
            message = checked["message"]
            found = [issue["category"] for issue in checked["issues"]]
        correct = status in ("OK", "NO_ACTION") and sorted(found) == sorted(case["expected"])
        results.append(
            {"name": case["name"], "expected": case["expected"], "found": found, "status": status,
             "correct": correct, "tokens": tokens, "message": message, "answer": answer_text}
        )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test the prompt on made-up reviews.")
    parser.add_argument("--model", help="OpenAI model name (default: OPENAI_MODEL from .env)")
    parser.add_argument("--cases", default="examples/prompt_test_cases.json")
    args = parser.parse_args()

    with open(args.cases, encoding="utf-8") as file:
        cases = json.load(file)
    llm = OpenAILLM(model=args.model)
    results = check_cases(cases, llm)

    print("Model:", llm.model)
    for r in results:
        mark = "OK  " if r["correct"] else "MISS"
        print(" ", mark, r["name"], "| expected", r["expected"], "| found", r["found"], "|", r["status"])
    print("Correct:", sum(r["correct"] for r in results), "of", len(results))
    print("Tokens :", sum(r["tokens"] for r in results))

    os.makedirs("logs", exist_ok=True)
    name = "logs/prompt_check_" + llm.model + "_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".json"
    with open(name, "w", encoding="utf-8") as file:
        json.dump({"model": llm.model, "results": results}, file, indent=2, ensure_ascii=False)
    print("Log    :", name)
