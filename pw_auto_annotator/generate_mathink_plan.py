#!/usr/bin/env python3
"""Generate a DRAFT semantic MathInk plan from OCR, ASR and the slide image.

The generated plan is intentionally marked as requiring teacher review. The
LLM proposes annotations; local validators enforce renderer compatibility.
"""
from __future__ import annotations
import argparse
import io
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from PIL import Image
from math_expression_parser import parse_math_expression, MathExpressionError

ROOT = Path(__file__).resolve().parent

# Gemini receives a deliberately flat schema. Recursive semantic MathInk trees
# are compiled locally from the compact expression DSL after the response.
# This avoids Gemini's schema-flattening limit while keeping strict local checks.
EVENT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "id": {"type": "string"},
        "action": {"type": "string", "enum": ["write", "append_radical", "underline", "circle", "highlight"]},
        "start": {"type": "number"},
        "end": {"type": "number"},
        "phrase": {"type": "string"},
        "expression": {"type": "string"},
        "x": {"type": "number"},
        "baseline": {"type": "number"},
        "size": {"type": "number"},
        "target": {"type": "string"},
        "target_text": {"type": "string"},
    },
    "required": ["id", "action", "start", "end", "phrase", "expression", "x", "baseline", "size", "target", "target_text"],
}

OUTPUT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string"},
        "events": {"type": "array", "items": EVENT_SCHEMA},
    },
    "required": ["title", "events"],
}

SYSTEM_PROMPT = """You are the annotation planner for MathInk, an educational-video tool.
You receive a question-slide image, OCR text and bounding boxes, and a timestamped teacher transcript.
Return a concise DRAFT plan. A teacher must review every event before rendering.

RETURN JSON with exactly this shape:
- Root: title (string), events (array).
- Every event has: id, action, start, end, phrase, expression, x, baseline, size, target, target_text.
- All fields are required. Use empty strings for unused string fields and 0 for unused numeric fields.
- action is one of: write, append_radical, underline, circle, highlight.

MATH EXPRESSION NOTATION (the application compiles this to MathInk's semantic tree):
- Use sqrt{...} for a complete square root; never write the word SQRT as visible content.
- If the teacher first writes only the radical hook before saying/writing its contents, use the special notation sqrt_open (for example: d=sqrt_open), then use a later append_radical event targeting that write event. Do not encode an open radical as empty braces.
- Use ^2 for superscript 2 and x_1 / x_2 / y_1 / y_2 for subscripts.
- Use frac{numerator}{denominator} for fractions.
- Use parentheses, digits, lowercase variables and + - =.
- Example notation: d=sqrt{(x_2-x_1)^2+(y_2-y_1)^2}.
- This notation is an input DSL, not text that will be displayed. The local parser converts sqrt, ^, _, and frac to actual mathematical layout nodes.

EVENT RULES
1. phrase MUST be copied verbatim from the transcript. Times must overlap the spoken words motivating the action; do not spread actions evenly.
   - Every phrase must be one contiguous sequence of consecutive spoken words from the transcript.
   - NEVER combine words from separate spoken portions while skipping intervening words.
   - If an equation is constructed across multiple spoken portions, create separate events. Each event must cite only the exact contiguous phrase that motivates that particular update.
   - Use the word-level timestamps to align start and end to the actual cited phrase. Do not include unrelated narration or long gaps in an event's timing.
   - An expression may contain previously established mathematical content plus the new update. Its phrase must still refer only to the newly spoken portion.

3. Preserve the teacher's mathematical teaching progression.
   - Do not jump directly to the final expression when the teacher explains intermediate steps.
   - When X and Y substitutions are explained in separate spoken portions, represent their updates separately.
   - Preserve meaningful intermediate arithmetic steps, such as evaluating squares and simplifying sums, when explicitly narrated.
   - Include a spoken mathematical extension or condition when it contributes a distinct useful formula or annotation.
   - Prefer meaningful progressive updates over combining several spoken steps into one event.
   - Represent each distinct mathematical state that the teacher explicitly explains.
   - When the teacher states an intermediate expression and then evaluates or simplifies it, create separate events for those stages. For example, do not collapse a spoken expression such as 3 squared plus 4 squared directly into its evaluated form 9 plus 16.
   - When the teacher states a square-root expression and subsequently states its evaluated result, such as square root of 25 followed by distance equals 5, represent these as separate updates.
   - Do not omit a useful generalization or formula extension merely because it is not needed for the specific question. For example, when the teacher explains the additional z-coordinate term, include that formula extension in its own event.
   - When extending an existing expression inside a radical, prefer append_radical with the correct earlier event reference.
   - Keep distinct updates separate even when their spoken phrases occur close together. Each event must use its own contiguous transcript phrase and corresponding timestamps.
   - Use the available event budget to preserve the meaningful teaching sequence. Do not optimize for the smallest possible event count.

2. Keep events inside audio duration and canvas. Avoid covering printed question text, diagrams or options. Use blank slide space.
3. Use no more than 10 meaningful events unless the narration clearly needs more. Do not duplicate equations unnecessarily.
4. write: set expression, x, baseline, size; set target and target_text to empty strings.
5. append_radical: expression is ONLY the continuation to append inside a previously written complete or open radical; target is the earlier write event id; x, baseline and size are 0; target_text is empty.
6. underline/circle/highlight: expression and target are empty; x, baseline and size are 0; target_text must match exact OCR-visible text.
   - highlight: emphasize a meaningful printed phrase or value explicitly referenced by the teacher.
   - circle: draw a freehand loop around an OCR-visible target.
   - underline: draw a freehand stroke beneath an OCR-visible target.
   - All geometry is resolved from the current uploaded slide's OCR. Never invent pixel coordinates.
7. Use simple lowercase variables and supported glyphs only: d, s, t, v, x, y, z, u, n, i; digits 0, 1, 2, 3, 4, 5, 6, 9; =, +, -, parentheses, implication arrow, and space. The local validator rejects unsupported glyphs.
8. Never output empty braces. Invalid examples: sqrt{}, frac{}{t}, frac{d}{}. Every complete sqrt{...} must contain a non-empty radicand; every frac{...}{...} must contain a non-empty numerator and denominator. For a deliberate unfinished radical hook, use sqrt_open only, and only when a later append_radical event fills it. Do not use empty parentheses or empty fraction components.
9. Return only the JSON object. Do not use markdown fences or prose.
10. Do not claim mathematical verification. The teacher must review the plan before rendering."""


def load_bundle(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read analysis bundle {path}: {exc}") from exc
    for key in ("image", "audio", "analysis"):
        if key not in data:
            raise ValueError(f"Analysis bundle is missing '{key}'")
    if not data["audio"].get("transcript", {}).get("segments"):
        raise ValueError("Transcript has no segments. Re-run prepare_lesson.py and check the ASR output.")
    return data


def make_gemini_image_part(image_path: Path, max_side: int = 1600):
    """Create a compact JPEG image Part for the Google Gen AI SDK."""
    from google.genai import types

    with Image.open(image_path) as source:
        image = source.convert("RGB")
        image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=88, optimize=True)
    return types.Part.from_bytes(data=buffer.getvalue(), mime_type="image/jpeg")


def validate_math_node_structure(node: Any, *, event_id: str, depth: int = 0, counter: list[int] | None = None) -> None:
    """Validate the semantic tree before passing it to the renderer."""
    if counter is None:
        counter = [0]
    counter[0] += 1
    if depth > 12 or counter[0] > 256:
        raise ValueError(f"Event {event_id} math layout is too deeply nested or too large")
    if not isinstance(node, dict):
        raise ValueError(f"Event {event_id} contains a non-object math node")
    kind = node.get("type")
    if kind == "row":
        children = node.get("children")
        if not isinstance(children, list) or not children:
            raise ValueError(f"Event {event_id} row node must contain a non-empty children array")
        for child in children:
            validate_math_node_structure(child, event_id=event_id, depth=depth + 1, counter=counter)
    elif kind in {"symbol", "operator", "text"}:
        if not isinstance(node.get("value"), str) or not node["value"]:
            raise ValueError(f"Event {event_id} {kind} node must contain a non-empty value")
    elif kind == "fence":
        if not isinstance(node.get("open"), str) or not isinstance(node.get("close"), str) or not isinstance(node.get("body"), dict):
            raise ValueError(f"Event {event_id} fence node requires open, body and close")
        validate_math_node_structure(node["body"], event_id=event_id, depth=depth + 1, counter=counter)
    elif kind in {"superscript", "subscript"}:
        if not isinstance(node.get("base"), dict) or not isinstance(node.get("script"), dict):
            raise ValueError(f"Event {event_id} {kind} node requires base and script")
        validate_math_node_structure(node["base"], event_id=event_id, depth=depth + 1, counter=counter)
        validate_math_node_structure(node["script"], event_id=event_id, depth=depth + 1, counter=counter)
    elif kind == "radical":
        if not isinstance(node.get("radicand"), dict):
            raise ValueError(f"Event {event_id} radical node requires radicand")
        validate_math_node_structure(node["radicand"], event_id=event_id, depth=depth + 1, counter=counter)
    elif kind == "radical_open":
        # Intentional intermediate teacher gesture: radical hook is written
        # now and its radicand is appended by a later append_radical event.
        if set(node) != {"type"}:
            raise ValueError(f"Event {event_id} radical_open node must not contain a radicand")
    elif kind == "fraction":
        if not isinstance(node.get("numerator"), dict) or not isinstance(node.get("denominator"), dict):
            raise ValueError(f"Event {event_id} fraction node requires numerator and denominator")
        validate_math_node_structure(node["numerator"], event_id=event_id, depth=depth + 1, counter=counter)
        validate_math_node_structure(node["denominator"], event_id=event_id, depth=depth + 1, counter=counter)
    else:
        raise ValueError(f"Event {event_id} contains unsupported math node type {kind!r}")


def request_gemini_structured_output(client: Any, types: Any, *, model: str, payload: dict[str, Any], image_part: Any, max_output_tokens: int):
    """Call Gemini with a flat schema; fall back to JSON mode only on schema-complexity errors.

    The fallback is still guarded by strict local parsing and semantic validation.
    """
    contents = [json.dumps(payload, ensure_ascii=False), image_part]
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        response_mime_type="application/json",
        response_json_schema=OUTPUT_SCHEMA,
        temperature=0.2,
        max_output_tokens=max_output_tokens,
    )
    try:
        return client.models.generate_content(model=model, contents=contents, config=config)
    except Exception as exc:
        message = str(exc).casefold()
        schema_too_complex = any(term in message for term in (
            "flatten schema", "schema is too complex", "too complex to process",
            "constraint has too many states", "too much branching",
        ))
        if not schema_too_complex:
            raise
        print(
            "WARNING: Gemini rejected constrained-schema compilation; retrying JSON mode. "
            "The local MathInk parser and validators will enforce the output contract.",
            file=sys.stderr,
        )
        fallback_config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            temperature=0.2,
            max_output_tokens=max_output_tokens,
        )
        return client.models.generate_content(model=model, contents=contents, config=fallback_config)


def _node_values(node: Any):
    if not isinstance(node, dict):
        return
    kind = node.get("type")
    if kind in {"symbol", "operator", "text"} and isinstance(node.get("value"), str):
        yield node["value"]
    for key in ("children",):
        children = node.get(key)
        if isinstance(children, list):
            for child in children:
                yield from _node_values(child)
    for key in ("base", "script", "radicand", "numerator", "denominator", "body"):
        child = node.get(key)
        if isinstance(child, dict):
            yield from _node_values(child)
    for key in ("open", "close"):
        if isinstance(node.get(key), str):
            yield node[key]


def _transcript_phrase_windows(audio: dict[str, Any], phrase: str) -> list[dict[str, Any]]:
    """Find contiguous transcript phrase matches and their timestamp windows.

    Word-level timestamps are preferred. Segment-level timestamps remain
    supported as a fallback for older transcripts.
    """
    import math

    transcript = audio.get("transcript", {})
    timeline = []

    def valid_time_pair(start_value, end_value):
        try:
            start = float(start_value)
            end = float(end_value)
        except (TypeError, ValueError):
            return None

        if not math.isfinite(start) or not math.isfinite(end) or end < start:
            return None

        return start, end

    for segment in transcript.get("segments", []):
        segment_window = valid_time_pair(
            segment.get("start"), segment.get("end")
        )

        words = segment.get("words", [])

        if isinstance(words, list) and words:
            for word in words:
                if not isinstance(word, dict):
                    continue

                text = str(word.get("text", ""))
                word_window = valid_time_pair(
                    word.get("start"), word.get("end")
                )

                precise = word_window is not None

                if word_window is None:
                    word_window = segment_window

                start, end = word_window if word_window else (None, None)

                for token in re.findall(r"[\w]+", text.casefold(), flags=re.UNICODE):
                    timeline.append({
                        "token": token,
                        "start": start,
                        "end": end,
                        "precise": precise,
                    })
        else:
            text = str(segment.get("text", ""))
            start, end = segment_window if segment_window else (None, None)

            for token in re.findall(r"[\w]+", text.casefold(), flags=re.UNICODE):
                timeline.append({
                    "token": token,
                    "start": start,
                    "end": end,
                    "precise": False,
                })

    phrase_tokens = re.findall(r"[\w]+", phrase.casefold(), flags=re.UNICODE)

    if not phrase_tokens:
        return []

    windows = []
    count = len(phrase_tokens)

    for index in range(len(timeline) - count + 1):
        matched = timeline[index:index + count]

        if [item["token"] for item in matched] != phrase_tokens:
            continue

        precise = all(
            item["precise"] and item["start"] is not None and item["end"] is not None
            for item in matched
        )

        windows.append({
            "start": min(item["start"] for item in matched)
                     if precise else None,
            "end": max(item["end"] for item in matched)
                   if precise else None,
            "precise": precise,
        })

    return windows


def validate_transcript_alignment(audio: dict[str, Any], event: dict[str, Any],
                                  *, tolerance: float = 1.50) -> None:
    """Validate transcript grounding and, when available, word-level timing."""
    import math

    event_id = event["id"]
    phrase = event.get("source_phrase", "")

    windows = _transcript_phrase_windows(audio, phrase)

    if not windows:
        raise ValueError(
            f"Event {event_id} source_phrase is not a verbatim phrase "
            f"in the transcript: {phrase!r}"
        )

    precise_windows = [window for window in windows if window["precise"]]

    # Older segment-level transcripts cannot support precise timing checks.
    if not precise_windows:
        return

    event_start = float(event["start"])
    event_end = float(event["end"])

    if not math.isfinite(event_start) or not math.isfinite(event_end):
        raise ValueError(f"Event {event_id} has non-finite event timing")

    # If a phrase occurs more than once, select the occurrence closest
    # to the event's proposed start/end window.
    matched = min(
        precise_windows,
        key=lambda window: (
            abs(event_start - window["start"])
            + abs(event_end - window["end"])
        ),
    )

    start_delta = abs(event_start - matched["start"])
    end_delta = abs(event_end - matched["end"])

    overlaps = (
        event_end >= matched["start"]
        and event_start <= matched["end"]
    )

    if (
        start_delta > tolerance
        or end_delta > tolerance
        or not overlaps
    ):
        raise ValueError(
            f"Event {event_id} timing {event_start:.2f}-{event_end:.2f}s "
            f"does not align with word timestamps for phrase {phrase!r}. "
            f"Matched phrase window: {matched['start']:.2f}-"
            f"{matched['end']:.2f}s; allowed boundary difference: "
            f"{tolerance:.2f}s"
        )


def _validate_and_normalize_semantic_draft(draft: dict[str, Any], bundle: dict[str, Any], model_name: str | None = None) -> dict[str, Any]:
    from math_ink_engine import glyph, row_measure

    image = bundle["image"]
    audio = bundle["audio"]
    width, height = int(image["width"]), int(image["height"])
    duration = float(audio["duration_seconds"])
    events = draft.get("events")
    if not isinstance(events, list) or not events:
        raise ValueError("Planner returned no annotation events")
    seen: set[str] = set()
    prior_events: dict[str, dict[str, Any]] = {}
    normalized_events = []
    for index, raw in enumerate(events):
        event = dict(raw)
        event_id = event.get("id") or f"event_{index + 1:02d}"
        if event_id in seen:
            raise ValueError(f"Duplicate event id: {event_id}")
        seen.add(event_id)
        event["id"] = event_id
        start, end = float(event["start"]), float(event["end"])
        if start < 0 or end <= start or end > duration + 0.05:
            raise ValueError(f"Event {event_id} has an invalid time window {start:.3f}-{end:.3f}s")
        if not event.get("source_phrase", "").strip():
            raise ValueError(f"Event {event_id} has no transcript source_phrase")
        typ = event["type"]
        if typ == "write_math":
            if not isinstance(event.get("layout"), dict):
                raise ValueError(f"Event {event_id} needs a semantic layout")
            validate_math_node_structure(event["layout"], event_id=event_id)
            if event.get("x") is None or event.get("baseline") is None or event.get("size") is None:
                raise ValueError(f"Event {event_id} needs x, baseline and size")
            for text in _node_values(event["layout"]):
                for char in text:
                    if char == " ":
                        continue
                    normalized_char = "-" if char in ("−", "–") else char
                    try:
                        glyph(normalized_char)
                    except Exception as exc:
                        raise ValueError(f"Event {event_id} uses unsupported glyph {char!r}; revise the plan or extend the glyph bank") from exc
            measured_width = row_measure(event["layout"], float(event["size"]))[0]
            event["x"] = float(event["x"]); event["baseline"] = float(event["baseline"]); event["size"] = float(event["size"])
            if event["x"] < 0 or event["x"] + measured_width > width:
                raise ValueError(f"Event {event_id} writing layout exceeds canvas width")
            if event["baseline"] - event["size"] * 1.3 < 0 or event["baseline"] + event["size"] * 0.35 > height:
                raise ValueError(f"Event {event_id} writing layout exceeds canvas height")
        elif typ == "append_radical_term":
            target_id = event.get("target_event_id")
            target = prior_events.get(target_id)
            if target is None or target.get("type") != "write_math":
                raise ValueError(f"Event {event_id} must append to an earlier write_math event")
            if not isinstance(event.get("layout"), dict):
                raise ValueError(f"Event {event_id} needs a semantic layout")
            validate_math_node_structure(event["layout"], event_id=event_id)
            def contains_radical(node):
                if not isinstance(node, dict): return False
                if node.get("type") in {"radical", "radical_open"}: return True
                for key in ("children",):
                    children = node.get(key)
                    if isinstance(children, list) and any(contains_radical(child) for child in children): return True
                for key in ("base", "script", "radicand", "numerator", "denominator", "body"):
                    if contains_radical(node.get(key)): return True
                return False
            if not contains_radical(target.get("layout")):
                raise ValueError(f"Event {event_id} target {target_id} does not contain a radical")
            for text in _node_values(event["layout"]):
                for char in text:
                    if char == " ":
                        continue
                    normalized_char = "-" if char in ("−", "–") else char
                    try:
                        glyph(normalized_char)
                    except Exception as exc:
                        raise ValueError(f"Event {event_id} uses unsupported glyph {char!r}; revise the plan or extend the glyph bank") from exc
        elif typ == "highlight":
            bbox = event.get("bbox")
            if not isinstance(bbox, list) or len(bbox) != 4:
                raise ValueError(
                    f"Event {event_id} highlight needs bbox [x, y, width, height]"
                )

            try:
                bx, by, bw, bh = [float(v) for v in bbox]
            except (TypeError, ValueError):
                raise ValueError(f"Event {event_id} highlight bbox must contain numbers")

            if not all(math.isfinite(v) for v in (bx, by, bw, bh)):
                raise ValueError(f"Event {event_id} highlight bbox must be finite")

            if (
                bx < 0 or by < 0 or bw <= 0 or bh <= 0
                or bx + bw > width or by + bh > height
            ):
                raise ValueError(
                    f"Event {event_id} highlight bbox exceeds the slide canvas"
                )

            opacity = event.get("opacity", 0.32)
            if (
                isinstance(opacity, bool)
                or not isinstance(opacity, (int, float))
                or not math.isfinite(float(opacity))
                or not 0.05 <= float(opacity) <= 0.65
            ):
                raise ValueError(
                    f"Event {event_id} highlight opacity must be between 0.05 and 0.65"
                )

            color = event.get("color", "#FFE36E")
            if not isinstance(color, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
                raise ValueError(f"Event {event_id} highlight color must be #RRGGBB")

            if not isinstance(event.get("target_text"), str) or not event["target_text"].strip():
                raise ValueError(f"Event {event_id} highlight needs an OCR target_text")

            event["bbox"] = [bx, by, bw, bh]
            event["opacity"] = float(opacity)
            event["color"] = color

        elif typ == "paths":
            paths = event.get("paths")
            if not isinstance(paths, list) or not paths:
                raise ValueError(f"Event {event_id} needs at least one path")
            converted = []
            for path_index, path in enumerate(paths):
                points = path.get("points", [])
                if len(points) < 2:
                    raise ValueError(f"Event {event_id} path {path_index} needs at least two points")
                coords = []
                for point in points:
                    x, y = float(point["x"]), float(point["y"])
                    if not (0 <= x < width and 0 <= y < height):
                        raise ValueError(f"Event {event_id} has out-of-canvas path point ({x},{y})")
                    coords.append([x, y])
                stroke_width = float(path["width"])
                if not math.isfinite(stroke_width) or stroke_width <= 0:
                    raise ValueError(
                        f"Event {event_id} path {path_index} width must be positive and finite"
                    )

                normalized_path = {"points": coords, "width": stroke_width}

                if "pressure" in path:
                    raw_pressure = path["pressure"]
                    if not isinstance(raw_pressure, list) or len(raw_pressure) != len(coords):
                        raise ValueError(
                            f"Event {event_id} path {path_index} pressure must match its point count"
                        )

                    try:
                        pressure = [float(v) for v in raw_pressure]
                    except (TypeError, ValueError):
                        raise ValueError(
                            f"Event {event_id} path {path_index} pressure values must be numeric"
                        )

                    if any(
                        not math.isfinite(v) or not 0.4 <= v <= 1.5
                        for v in pressure
                    ):
                        raise ValueError(
                            f"Event {event_id} path {path_index} pressure must be between 0.4 and 1.5"
                        )

                    normalized_path["pressure"] = pressure

                converted.append(normalized_path)
            event["paths"] = converted
        else:
            raise ValueError(f"Event {event_id} has unsupported type {typ!r}")
        normalized_events.append(event)
        prior_events[event_id] = event

    # Independently verify contiguous transcript grounding and timing.
    for event in normalized_events:
        validate_transcript_alignment(audio, event)

    plan = {
        "name": draft.get("title", "MathInk lesson draft"),
        "version": "1.0.0-draft",
        "canvas": {"width": width, "height": height, "source_aspect_ratio": f"{width}:{height}", "preserve_source_aspect_ratio": True},
        "audio": {"source": audio.get("filename", "teacher_audio"), "duration_seconds": duration,
                  "alignment_granularity": bundle["analysis"].get("timestamp_granularity", "segment"),
                  "preservation": "original supplied audio; no enhancement"},
        "style": {"ink": "reference-conditioned dark graphite", "writer_model": "MathInk teacher glyph bank and custom strokes"},
        "events": normalized_events,
        "quality_gates": [
            "Teacher must review the transcript and every annotation before rendering.",
            "MathInk semantic nodes are used for radicals, fractions, superscripts and subscripts.",
            "All event times fit within the original audio duration.",
            "All coordinates fit within the supplied slide canvas.",
            "Unsupported glyphs are rejected; no silent text-font fallback is allowed.",
            "Original teacher narration is preserved without enhancement."
        ],
        "review": {"status": "needs_teacher_review", "generated_by": model_name or os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
                   "source_image": image.get("filename"), "source_audio": audio.get("filename")}
    }
    return plan



def _norm_ocr_tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", str(text).casefold())


def _find_ocr_bbox(bundle: dict[str, Any], target_text: str) -> tuple[float, float, float, float]:
    words = bundle.get("image", {}).get("ocr", {}).get("words", [])
    target = _norm_ocr_tokens(target_text)
    if not target:
        raise ValueError("Gesture target_text must contain visible OCR text")
    normalized = [_norm_ocr_tokens(w.get("text", "")) for w in words]
    flat = [token for group in normalized for token in group]
    for i in range(len(flat) - len(target) + 1):
        if flat[i:i + len(target)] != target:
            continue
        # Map the matched flattened OCR token range back to word boxes.
        cursor = 0
        matched_words = []
        for word, tokens in zip(words, normalized):
            next_cursor = cursor + len(tokens)
            if next_cursor > i and cursor < i + len(target):
                matched_words.append(word)
            cursor = next_cursor
        boxes = [w.get("bbox") for w in matched_words if isinstance(w.get("bbox"), list) and len(w["bbox"]) == 4]
        if boxes:
            x0 = min(float(b[0]) for b in boxes)
            y0 = min(float(b[1]) for b in boxes)
            x1 = max(float(b[0] + b[2]) for b in boxes)
            y1 = max(float(b[1] + b[3]) for b in boxes)
            return x0, y0, x1, y1
    raise ValueError(f"Could not locate gesture target {target_text!r} in OCR words")


def _gesture_event(raw: dict[str, Any], bundle: dict[str, Any]) -> dict[str, Any]:
    """Resolve any OCR target into reusable highlight or pen-gesture geometry."""
    import hashlib
    import math

    width = int(bundle["image"]["width"])
    height = int(bundle["image"]["height"])
    x0, y0, x1, y1 = _find_ocr_bbox(bundle, raw["target_text"])

    base = {
        "id": raw["id"],
        "start": raw["start"],
        "end": raw["end"],
        "source_phrase": raw["phrase"],
        "target_text": raw["target_text"],
    }

    box_height = max(1.0, y1 - y0)

    if raw["action"] == "highlight":
        pad_x = max(5.0, box_height * 0.07)
        pad_y = max(3.0, box_height * 0.055)

        left = max(0.0, x0 - pad_x)
        top = max(0.0, y0 - pad_y)
        right = min(float(width), x1 + pad_x)
        bottom = min(float(height), y1 + pad_y)

        return {
            **base,
            "type": "highlight",
            "bbox": [left, top, right - left, bottom - top],
            "color": "#FFE36E",
            "opacity": 0.32,
            "purpose": f"highlight OCR target {raw['target_text']!r}",
        }

    if raw["action"] == "underline":
        pad = max(5.0, box_height * 0.16)
        y = min(height - 2.0, y1 + pad)
        points = [
            {"x": max(1.0, x0 - 2), "y": y},
            {"x": x0 + (x1 - x0) * 0.28, "y": y + 1.2},
            {"x": x0 + (x1 - x0) * 0.55, "y": y - 0.7},
            {"x": x0 + (x1 - x0) * 0.8, "y": y + 0.8},
            {"x": min(width - 2.0, x1 + 2), "y": y},
        ]
        return {
            **base,
            "type": "paths",
            "paths": [{"points": points, "width": 2.6}],
            "purpose": f"underline OCR target {raw['target_text']!r}",
        }

    if raw["action"] == "circle":
        pad = max(5.0, box_height * 0.16)
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        half_w, half_h = (x1 - x0) / 2.0, (y1 - y0) / 2.0

        available_rx = min(cx - 2.0, width - 2.0 - cx)
        available_ry = min(cy - 2.0, height - 2.0 - cy)

        if available_rx < half_w or available_ry < half_h:
            raise ValueError(
                f"Circle target {raw['target_text']!r} is outside usable slide bounds"
            )

        rx = min(half_w + pad, available_rx)
        ry = min(half_h + pad, available_ry)

        # Deterministic variation: same OCR target and canvas produce the same loop.
        seed = (
            f"{raw['target_text'].casefold()}|"
            f"{x0:.2f}|{y0:.2f}|{x1:.2f}|{y1:.2f}|{width}|{height}"
        )
        digest = hashlib.sha256(seed.encode("utf-8")).digest()
        phase = int.from_bytes(digest[:4], "big") / 0xFFFFFFFF * 2.0 * math.pi

        points = []
        pressure = []
        samples = 73
        turns = 2.0 * math.pi * 0.985

        for j in range(samples):
            u = j / (samples - 1)
            angle = phase + turns * u

            wobble_x = (
                1.0
                + 0.026 * math.sin(3.0 * angle + phase)
                + 0.013 * math.cos(5.0 * angle - 0.3)
            )
            wobble_y = (
                1.0
                + 0.034 * math.sin(2.0 * angle + phase + 0.6)
                + 0.012 * math.cos(4.0 * angle)
            )

            px = cx + rx * wobble_x * math.cos(angle)
            px += rx * 0.012 * math.sin(2.0 * angle + phase)

            py = cy + ry * wobble_y * math.sin(angle)
            py += ry * 0.012 * math.cos(3.0 * angle + phase)

            points.append({
                "x": min(float(width - 1), max(0.0, px)),
                "y": min(float(height - 1), max(0.0, py)),
            })

            force = (
                0.84
                + 0.14 * math.sin(2.0 * angle + phase)
                + 0.055 * math.cos(5.0 * angle - phase)
            )
            pressure.append(max(0.65, min(1.10, force)))

        return {
            **base,
            "type": "paths",
            "paths": [{
                "points": points,
                "width": 2.8,
                "pressure": pressure,
            }],
            "purpose": f"circle OCR target {raw['target_text']!r}",
        }

    raise ValueError(f"Unsupported gesture action: {raw['action']!r}")


def validate_flat_draft_shape(draft: dict[str, Any]) -> None:
    """Validate JSON-mode fallback output before any type-specific conversion."""
    import math
    if not isinstance(draft, dict) or not isinstance(draft.get("title"), str):
        raise ValueError("Gemini draft must be an object with a string title")
    events = draft.get("events")
    if not isinstance(events, list) or not events:
        raise ValueError("Gemini draft must contain a non-empty events array")
    if len(events) > 40:
        raise ValueError("Gemini draft contains too many events (maximum 40)")
    required = {"id", "action", "start", "end", "phrase", "expression", "x", "baseline", "size", "target", "target_text"}
    allowed_actions = {"write", "append_radical", "underline", "circle", "highlight"}
    string_fields = {"id", "action", "phrase", "expression", "target", "target_text"}
    numeric_fields = {"start", "end", "x", "baseline", "size"}
    for index, event in enumerate(events):
        label = f"Event {index + 1}"
        if not isinstance(event, dict):
            raise ValueError(f"{label} must be a JSON object")
        missing = required - set(event)
        extra = set(event) - required
        if missing:
            raise ValueError(f"{label} is missing required fields: {', '.join(sorted(missing))}")
        if extra:
            raise ValueError(f"{label} contains unsupported fields: {', '.join(sorted(extra))}")
        for key in string_fields:
            if not isinstance(event[key], str):
                raise ValueError(f"{label}.{key} must be a string")
        for key in numeric_fields:
            value = event[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValueError(f"{label}.{key} must be a finite number")
        if event["action"] not in allowed_actions:
            raise ValueError(f"{label}.action must be one of {sorted(allowed_actions)}")
        if not event["id"].strip() or not event["phrase"].strip():
            raise ValueError(f"{label} requires non-empty id and phrase")
        if event["end"] <= event["start"]:
            raise ValueError(f"{label} end must be greater than start")
        if event["action"] == "write":
            if not event["expression"].strip() or event["size"] <= 0:
                raise ValueError(f"{label} write action requires expression and positive size")
        elif event["action"] == "append_radical":
            if not event["expression"].strip() or not event["target"].strip():
                raise ValueError(f"{label} append_radical requires expression and target event id")
        elif event["action"] in {"underline", "circle", "highlight"} and not event["target_text"].strip():
            raise ValueError(f"{label} {event['action']} action requires target_text")


def compile_flat_draft(draft: dict[str, Any], bundle: dict[str, Any]) -> dict[str, Any]:
    """Compile Gemini's flat event DTO into the renderer's semantic plan shape."""
    validate_flat_draft_shape(draft)
    events = draft["events"]
    compiled = []
    for index, raw in enumerate(events):
        action = raw["action"]
        base = {
            "id": raw.get("id") or f"event_{index + 1:02d}",
            "start": raw.get("start"), "end": raw.get("end"),
            "source_phrase": raw.get("phrase", ""),
        }
        if action == "write":
            try:
                layout = parse_math_expression(raw.get("expression", ""))
            except MathExpressionError as exc:
                raise ValueError(f"Event {base['id']} has an invalid MathInk expression: {exc}") from exc
            compiled.append({
                **base, "type": "write_math", "x": raw.get("x"),
                "baseline": raw.get("baseline"), "size": raw.get("size"),
                "layout": layout, "target_event_id": None, "paths": None, "purpose": None,
            })
        elif action == "append_radical":
            try:
                layout = parse_math_expression(raw.get("expression", ""))
            except MathExpressionError as exc:
                raise ValueError(f"Event {base['id']} has an invalid radical continuation: {exc}") from exc
            compiled.append({
                **base, "type": "append_radical_term", "x": None, "baseline": None,
                "size": None, "layout": layout, "target_event_id": raw.get("target"),
                "paths": None, "purpose": None,
            })
        elif action in {"underline", "circle", "highlight"}:
            compiled.append(_gesture_event(raw, bundle))
        else:
            raise ValueError(f"Event {base['id']} has unsupported flat action {action!r}")
    return {"title": draft.get("title", "MathInk lesson draft"), "events": compiled}


def validate_and_normalize_draft(draft: dict[str, Any], bundle: dict[str, Any], model_name: str | None = None) -> dict[str, Any]:
    """Accept the flat Gemini DTO (or legacy semantic draft) and validate it."""
    events = draft.get("events", [])
    if events and isinstance(events[0], dict) and "action" in events[0]:
        draft = compile_flat_draft(draft, bundle)
    return _validate_and_normalize_semantic_draft(draft, bundle, model_name=model_name)

def main() -> int:
    # Load the project-local .env even when the command is run from another cwd.
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path, help="analysis_bundle.json from prepare_lesson.py")
    parser.add_argument("--output", required=True, type=Path, help="Destination for the DRAFT MathInk plan JSON")
    parser.add_argument("--model", default=None, help="Gemini model ID (defaults to GEMINI_MODEL or gemini-3.8-flash)")
    parser.add_argument("--max-image-side", type=int, default=1600)
    parser.add_argument("--max-output-tokens", type=int, default=12000)
    args = parser.parse_args()

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("GEMINI_API_KEY is not set. Add it to the project .env file; no API request was made.")
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise SystemExit("Google Gen AI SDK missing. Install it with: python -m pip install -r requirements-ai.txt") from exc

    bundle_path = args.bundle.expanduser().resolve()
    bundle = load_bundle(bundle_path)
    image_path = Path(bundle["image"]["path"])
    if not image_path.is_file():
        raise SystemExit(f"Slide image recorded in the analysis bundle is missing: {image_path}")
    model = args.model or os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    output_path = args.output.expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    raw_output_path = output_path.with_name(output_path.stem + ".raw_response.json")

    payload = {
        "supported_glyphs": sorted(set("d s t v 0 1 2 3 4 6 = - ( ) ⇒ ² x y + 5 9 u n i z".split())),
        "image": {k: bundle["image"].get(k) for k in ("filename", "width", "height", "aspect_ratio")},
        "ocr": bundle["image"].get("ocr", {}),
        "audio": {k: bundle["audio"].get(k) for k in ("filename", "duration_seconds")},
        "transcript": bundle["audio"].get("transcript", {}),
        "supported_glyph_policy": "The renderer validates every glyph against the installed MathInk bank and fallback path set. Use compact expression notation sqrt{...}, frac{...}{...}, ^2 and _1; local code compiles notation into semantic MathInk structures."
    }
    image_part = make_gemini_image_part(image_path, args.max_image_side)
    client = genai.Client(api_key=api_key)
    try:
        response = request_gemini_structured_output(
            client, types, model=model, payload=payload,
            image_part=image_part, max_output_tokens=args.max_output_tokens,
        )
    except Exception as exc:
        # Keep the error actionable without ever printing the secret API key.
        raise RuntimeError(
            f"Gemini request failed ({type(exc).__name__}): {exc}. "
            "Check GEMINI_API_KEY, model availability, free-tier quota and network access."
        ) from exc

    output_text = getattr(response, "text", None)
    if not output_text:
        feedback = getattr(response, "prompt_feedback", None)
        candidates = getattr(response, "candidates", None)
        finish_reason = None
        if candidates:
            finish_reason = getattr(candidates[0], "finish_reason", None)
        raise RuntimeError(
            "Gemini returned no text. "
            f"Prompt feedback: {feedback!s}; finish reason: {finish_reason!s}. "
            "The request may have been blocked or hit an output limit."
        )
    # Preserve the model's raw JSON response locally before parsing/validation.
    # This makes malformed expressions diagnosable without spending another API call.
    raw_output_path.write_text(output_text.rstrip() + "\n", encoding="utf-8")
    try:
        draft = json.loads(output_text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Gemini output was not valid JSON: {exc}. "
            f"Raw response saved to: {raw_output_path}"
        ) from exc

    try:
        plan = validate_and_normalize_draft(draft, bundle, model_name=model)
    except (ValueError, MathExpressionError) as exc:
        raise ValueError(
            f"{exc}. Raw Gemini response saved to: {raw_output_path}"
        ) from exc
    output_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    validator = ROOT / "validate_math_ink_plan.py"
    subprocess.run([sys.executable, str(validator), str(output_path)], cwd=ROOT, check=True)
    print(f"DRAFT PLAN SAVED: {output_path}")
    print(f"  Raw response: {raw_output_path}")
    print(f"  Provider: Google Gemini API")
    print(f"  Model: {model}")
    print(f"  Events: {len(plan['events'])}")
    print("  Review status: REQUIRED before student-facing rendering")
    print("  Audio policy: original supplied audio preserved; no enhancement")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError) as exc:
        print(f"PLAN GENERATION FAILED: {exc}", file=sys.stderr)
        raise SystemExit(2)
