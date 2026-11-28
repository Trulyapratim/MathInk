#!/usr/bin/env python3
"""Advisory audit for mathematical narration not referenced by MathInk events."""

from __future__ import annotations

import argparse
from difflib import SequenceMatcher
import json
import re
from pathlib import Path
from typing import Any


MATH_TERMS = {
    "plus", "minus", "times", "multiply", "multiplied",
    "divide", "divided", "equals", "equal", "square",
    "squared", "root", "coordinate", "coordinates",
    "formula", "fraction", "numerator", "denominator",
    "substitute", "substitution", "distance", "equation",
    "expression", "power", "add", "subtract", "sum",
    "difference", "product", "quotient", "area", "volume",
    "angle", "triangle", "perimeter", "integral",
    "derivative", "limit", "value", "values",
    "point", "points", "under", "over",
}


def tokens(text: str) -> list[str]:
    return re.findall(r"[\w]+", str(text).casefold(), flags=re.UNICODE)


def build_timeline(transcript: dict[str, Any]) -> list[dict[str, Any]]:
    timeline = []

    for segment in transcript.get("segments", []):
        words = segment.get("words", [])

        if words:
            for word in words:
                if not isinstance(word, dict):
                    continue

                for token in tokens(word.get("text", "")):
                    timeline.append({
                        "token": token,
                        "start": word.get("start", segment.get("start")),
                        "end": word.get("end", segment.get("end")),
                    })
        else:
            for token in tokens(segment.get("text", "")):
                timeline.append({
                    "token": token,
                    "start": segment.get("start"),
                    "end": segment.get("end"),
                })

    return timeline


def is_math_token(token: str) -> bool:
    return (
        token in MATH_TERMS
        or token.isdigit()
        or bool(re.fullmatch(r"[a-z]\d+", token))
    )


def find_phrase_matches(
    timeline: list[dict[str, Any]],
    phrase: str,
) -> list[tuple[int, int]]:
    phrase_tokens = tokens(phrase)

    if not phrase_tokens:
        return []

    matches = []
    size = len(phrase_tokens)

    for index in range(len(timeline) - size + 1):
        window = timeline[index:index + size]

        if [item["token"] for item in window] == phrase_tokens:
            matches.append((index, index + size))

    return matches


def slide_covered_transcript_indices(
    bundle: dict[str, Any],
    timeline: list[dict[str, Any]],
) -> set[int]:
    """Identify transcript words read from text already visible on the slide.

    Uses ordered sequence alignment rather than a global word set, so a word
    such as 'distance' spoken later in a new explanation is not automatically
    treated as already visible.
    """
    ocr = bundle.get("image", {}).get("ocr", {})
    ocr_text = ocr.get("text", "")

    if not ocr_text:
        ocr_text = " ".join(
            word.get("text", "")
            for word in ocr.get("words", [])
        )

    ocr_tokens = tokens(ocr_text)
    spoken_tokens = [item["token"] for item in timeline]

    if not ocr_tokens or not spoken_tokens:
        return set()

    matcher = SequenceMatcher(
        None, spoken_tokens, ocr_tokens, autojunk=False
    )

    matched_indices = set()

    for block in matcher.get_matching_blocks():
        # Ignore isolated common-word matches. We want ordered text spans.
        if block.size >= 2:
            matched_indices.update(
                range(block.a, block.a + block.size)
            )

    return matched_indices


def audit_teaching_coverage(
    bundle: dict[str, Any],
    plan: dict[str, Any],
) -> dict[str, Any]:

    transcript = bundle["audio"]["transcript"]
    timeline = build_timeline(transcript)
    covered = set()
    unmatched_events = []

    for event in plan.get("events", []):
        phrase = event.get("source_phrase") or event.get("phrase", "")
        matches = find_phrase_matches(timeline, phrase)

        if not matches:
            unmatched_events.append(event.get("id", "unknown"))
            continue

        event_start = float(event.get("start", 0))

        def distance(match):
            first, last = match
            matched_start = timeline[first]["start"]
            matched_end = timeline[last - 1]["end"]

            if matched_start is None or matched_end is None:
                return float("inf")

            return (
                abs(event_start - float(matched_start))
                + abs(float(event.get("end", event_start)) - float(matched_end))
            )

        first, last = min(matches, key=distance)
        covered.update(range(first, last))

    math_indices = [
        i for i, item in enumerate(timeline)
        if is_math_token(item["token"])
    ]

    slide_indices = slide_covered_transcript_indices(bundle, timeline)

    slide_visible_indices = {
        i for i in math_indices
        if i in slide_indices and i not in covered
    }

    uncovered_indices = [
        i for i in math_indices
        if i not in covered and i not in slide_indices
    ]

    # Group nearby uncovered mathematical words into readable spans.
    spans = []
    current = []

    def save_span():
        if not current:
            return

        first = current[0]
        last = current[-1]

        spans.append({
            "start": first["start"],
            "end": last["end"],
            "text": " ".join(
                item["token"] for item in current
            ),
            "math_words": len(current),
        })

    for index in uncovered_indices:
        item = timeline[index]

        if current:
            previous = current[-1]

            try:
                gap = float(item["start"]) - float(previous["end"])
            except (TypeError, ValueError):
                gap = 0

            if gap > 2.0:
                save_span()
                current = []

        current.append(item)

    save_span()

    event_referenced_indices = {i for i in math_indices if i in covered}
    anchored = len(event_referenced_indices)

    return {
        "events_checked": len(plan.get("events", [])),
        "math_words_detected": len(math_indices),
        "math_words_referenced": anchored,
        "math_words_already_visible_on_slide": len(slide_visible_indices),
        "math_words_uncovered": len(uncovered_indices),
        "unmatched_events": unmatched_events,
        "uncovered_spans": spans,
        "review_required": True,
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

    report = audit_teaching_coverage(bundle, plan)

    print("\nMATHINK TEACHING COVERAGE AUDIT")
    print("=" * 48)
    print("Events checked:", report["events_checked"])
    print("Mathematical words detected:", report["math_words_detected"])
    print("Words referenced by events:", report["math_words_referenced"])
    print(
        "Words already visible on slide:",
        report["math_words_already_visible_on_slide"]
    )
    print("Uncovered mathematical words:", report["math_words_uncovered"])

    if report["unmatched_events"]:
        print("\nWARNING: Events without transcript phrase matches:")
        for event_id in report["unmatched_events"]:
            print(" -", event_id)

    print("\nPOTENTIALLY UNCOVERED MATHEMATICAL NARRATION")

    if not report["uncovered_spans"]:
        print("No uncovered mathematical narration detected.")
    else:
        for span in report["uncovered_spans"]:
            print(
                f"\n{span['start']}s - {span['end']}s"
                f" | {span['math_words']} math words"
            )
            print(" ", span["text"])

    print("\nThis report is advisory, not a correctness verdict.")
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
