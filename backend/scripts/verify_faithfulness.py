#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


def normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def sentence_split(value: str) -> list[str]:
    parts = [segment.strip() for segment in re.split(r"(?<=[.!?])\s+", value) if segment.strip()]
    return parts or [value.strip()]


def request_json(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as response:
        return json.loads(response.read().decode("utf-8"))


def verify_case(api_base: str, case: dict[str, Any]) -> tuple[bool, str]:
    response = request_json(
        f"{api_base}/api/assistant/chat",
        {
            "document_id": case["document_id"],
            "message": case["question"],
            "model_key": case.get("model_key", "llama3"),
        },
    )
    citations = response.get("citations", [])
    if not citations:
        return False, "assistant returned no citations"

    evidence = " ".join(citation["snippet"] for citation in citations)
    normalized_evidence = normalize(evidence)
    for sentence in sentence_split(response.get("message", "")):
        if normalize(sentence) not in normalized_evidence:
            return False, f"unsupported sentence: {sentence}"
    return True, "ok"


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify that assistant responses stay grounded in cited evidence.")
    parser.add_argument("--api-base", default="http://localhost:8000", help="Base URL of the running backend")
    parser.add_argument(
        "--cases",
        default=str(Path(__file__).resolve().parent / "verification_cases.json"),
        help="Path to the JSON file containing verification prompts",
    )
    args = parser.parse_args()

    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    failures: list[str] = []

    for case in cases["cases"]:
        try:
            ok, detail = verify_case(args.api_base, case)
        except urllib.error.URLError as error:
            print(f"Backend request failed: {error}")
            return 1
        if not ok:
            failures.append(f"{case['name']}: {detail}")

    if failures:
        print("Faithfulness verification failed:")
        for failure in failures:
            print(f" - {failure}")
        return 1

    print("Faithfulness verification passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
