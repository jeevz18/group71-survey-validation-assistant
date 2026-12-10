"""
Data and rules - quick demo for the video.

Run:   python -m src.rules.demo

Validates every planted test case and prints the result, so you can
show the rule engine working on its own (before the chatbot is ready).
"""

import json
from datetime import datetime

from src.rules import config
from src.rules.validator import validate_record, explain

FIXTURES = config.PROJECT_ROOT / "tests" / "fixtures" / "test_cases.json"


def main():
    data = json.loads(FIXTURES.read_text(encoding="utf-8"))
    now = datetime.fromisoformat(data["test_now"])
    print(f"Validating {len(data['cases'])} planted records (current time fixed at {now})\n")
    for case in data["cases"]:
        result = validate_record(case["record"], now=now)
        ok = "PASS" if result["status"] == case["expected_status"] else "MISMATCH"
        print(f"[{ok}] {case['case_id']} {case['description']}")
        print(f"       -> {result['status']}: {explain(result)}\n")


if __name__ == "__main__":
    main()
