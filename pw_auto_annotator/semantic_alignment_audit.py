#!/usr/bin/env python3
"""Advisory check for numerical values introduced before spoken/visible evidence."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}


def number_values_from_text(text: str) -> set[str]:
    """Extract standalone numeric values and common English number words.

    Alphanumeric variable names such as x2 are deliberately not treated
    as spoken numeric values.
    """
    pattern = r"(?<![A-Za-z0-9])\d+(?![A-Za-z0-9])|[A-Za-z]+"
    words = re.findall(pattern, str(text).casefold())

    result = set()
    index = 0

    while index < len(words):
        token = words[index]

        if token.isdigit():
            result.add(str(int(token)))
            index += 1
            continue

        value = NUMBER_WORDS.get(token)

        if value is None:
            index += 1
            continue

        # Combine simple spoken forms such as "twenty one".
        if (
            value >= 20
            and value % 10 == 0
            and index + 1 < len(words)
        ):
            following = NUMBER_WORDS.get(words[index + 1])
            if following is not None and 1 <= following <= 9:
                value += following
                index += 1

        result.add(str(value))
        index += 1

    return result


def numeric_literals_in_math(node: Any) -> set[str]:
    """Extract literal numbers, excluding subscript/superscript notation."""
    if not isinstance(node, dict):
        return set()

    kind = node.get("type")

    # Script numbers represent indices or powers, not numeric constants.
    if kind in {"subscript", "superscript"}:
        return numeric_literals_in_math(node.get("base"))

    if kind == "symbol":
        value = str(node.get("value", ""))
        if value.isdigit():
            return {str(int(value))}
        return set()

    result = set()

    for key in (
        "children", "body", "radicand",
        "numerator", "denominator", "base",
    ):
        child = node.get(key)

        if isinstance(child, list):
            for item in child:
                result.update(numeric_literals_in_math(item))
        elif isinstance(child, dict):
            result.update(numeric_literals_in_math(child))

    return result


def spoken_numbers_by(audio: dict[str, Any], event_end: float) -> set[str]:
    """Collect numeric values spoken by the completion of an event."""
    result = set()
    segments = audio.get("transcript", {}).get("segments", [])

    for segment in segments:
        words = segment.get("words", [])

        if isinstance(words, list) and words:
            for word in words:
                if not isinstance(word, dict):
                    continue

                try:
                    word_end = float(word["end"])
                except (KeyError, TypeError, ValueError):
                    continue

                if word_end <= event_end + 1e-6:
                    result.update(number_values_from_text(word.get("text", "")))
        else:
            try:
                segment_end = float(segment["end"])
            except (KeyError, TypeError, ValueError):
                continue

            # Do not assume a whole segment was spoken if the event ends
            # before that segment has finished.
            if segment_end <= event_end + 1e-6:
                result.update(number_values_from_text(segment.get("text", "")))

    return result


def audit_semantic_alignment(
    bundle: dict[str, Any],
    plan: dict[str, Any],
) -> dict[str, Any]:
    """Flag numeric literals unsupported by the audio or visible slide so far."""

    ocr_text = bundle.get("image", {}).get("ocr", {}).get("text", "")
    slide_numbers = number_values_from_text(ocr_text)

    findings = []
    checked = 0

    for event in plan.get("events", []):
        layout = event.get("layout")

        if not isinstance(layout, dict):
            continue

        checked += 1

        try:
            event_end = float(event["end"])
        except (KeyError, TypeError, ValueError):
            continue

        expression_numbers = numeric_literals_in_math(layout)
        spoken_numbers = spoken_numbers_by(bundle["audio"], event_end)

        evidence = spoken_numbers | slide_numbers
        unsupported = sorted(
            expression_numbers - evidence,
            key=lambda value: int(value),
        )

        if unsupported:
            findings.append({
                "event_id": event.get("id", "unknown"),
                "start": event.get("start"),
                "end": event.get("end"),
                "unsupported_numeric_literals": unsupported,
                "reason": (
                    "These numeric values were not detected in the spoken "
                    "transcript or slide OCR by this event's end time."
                ),
            })

    return {
        "math_events_checked": checked,
        "events_with_unavailable_numeric_evidence": len(findings),
        "findings": findings,
        "review_required": True,
        "audit_type": "numeric_evidence_advisory",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    try:
        bundle = json.loads(args.bundle.read_text(encoding="utf-8"))
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Cannot load input: {exc}")

    report = audit_semantic_alignment(bundle, plan)

    print("\nMATHINK NUMERIC-EVIDENCE AUDIT")
    print("=" * 48)
    print("Math events checked:", report["math_events_checked"])
    print(
        "Events with unavailable numeric evidence:",
        report["events_with_unavailable_numeric_evidence"],
    )

    if not report["findings"]:
        print("\nNo unsupported numeric literals detected.")
    else:
        for finding in report["findings"]:
            print(
                f"\n{finding['event_id']}: "
                f"{finding['start']}s - {finding['end']}s"
            )
            print(
                "  Values:",
                ", ".join(finding["unsupported_numeric_literals"]),
            )
            print(" ", finding["reason"])

    print("\nAdvisory only: this audit does not verify mathematical correctness.")
    print("Teacher review remains mandatory.")

    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print("\nReport saved:", args.output)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
