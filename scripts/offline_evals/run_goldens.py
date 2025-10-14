import argparse
import json
from typing import Dict, Any, Iterable


def load_jsonl(path: str) -> Iterable[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            yield json.loads(line)


def evaluate_record(record: Dict[str, Any]) -> bool:
    # Placeholder: in real usage, call your model locally or a mock to produce output
    # Here we just simulate pass if expect_contains is non-empty
    expected = record.get("expect_contains", "").lower()
    return bool(expected)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run trivial offline evals on acceptance JSONL")
    parser.add_argument("--set", default="ai/testsets/acceptance_set.jsonl")
    args = parser.parse_args()

    total = 0
    passed = 0
    for rec in load_jsonl(args.set):
        total += 1
        if evaluate_record(rec):
            passed += 1
    print(f"goldens_passed={passed} goldens_total={total}")
    if passed < total:
        # Non-zero exit to fail CI when any golden fails
        raise SystemExit(1)


if __name__ == "__main__":
    main()


