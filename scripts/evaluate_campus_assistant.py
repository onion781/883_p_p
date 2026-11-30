"""Evaluate local retrieval and rule behaviour without API calls."""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.campus_qa import answer_question


def main():
    cases_path = ROOT / "tests" / "campus_assistant_cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    results = []
    for case in cases:
        started = perf_counter()
        answer, mode, sources, notice = answer_question(
            case["question"], case.get("history", []), ""
        )
        elapsed_ms = round((perf_counter() - started) * 1000, 3)
        expected_sources = [case["expected_source"]] if case["expected_source"] else []
        source_passed = sources == expected_sources
        content_passed = case["expected_text"].casefold() in answer.casefold()
        results.append({
            **case,
            "passed": source_passed and content_passed,
            "source_check_passed": source_passed,
            "content_check_passed": content_passed,
            "actual_sources": sources,
            "actual_answer": answer,
            "mode": mode,
            "elapsed_ms": elapsed_ms,
        })

    passed = sum(result["passed"] for result in results)
    report = {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "Fixed local retrieval and rule checks. No DeepSeek calls.",
        "limitations": [
            "Cases are developer-authored and include examples used during development.",
            "Pass rate measures reference selection and expected text, not model answer quality.",
            "Local elapsed time excludes network and model response latency.",
        ],
        "cases": len(results),
        "passed": passed,
        "pass_rate": passed / len(results),
        "results": results,
    }
    output = ROOT / "tests" / "campus_assistant_results.json"
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Local evaluation: {passed}/{len(results)} passed.")
    for result in results:
        if not result["passed"]:
            print(f"FAIL: {result['name']}")
    print(f"Results: {output}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
