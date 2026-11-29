# Engineering decision log

## D-001 — Use an intermediate annotation plan
**Decision:** Represent visual actions as typed JSON events with start/end timestamps and normalized coordinates.

**Reason:** This separates AI reasoning from rendering, makes the process reproducible and allows a human to correct timing/placement without editing code.

**Rejected:** Ask a generative video model to create the final video in one step. This is less reliable for exact educational math, answer correctness and frame-accurate synchronization.

## D-002 — Use ASR timestamps, not duration heuristics
**Decision:** On the developer's Apple Silicon Mac, start with MLX Whisper word timestamps. Keep faster-whisper as the cross-platform fallback and WhisperX as the forced-alignment upgrade when timing accuracy needs improvement.

**Reason:** The narration should be the source of truth for the sequence and timing. Fixed percentage-of-audio scheduling is only a temporary fallback. MLX is a native Apple Silicon-oriented implementation; CTranslate2's Apple MPS path is still experimental in its current release notes.

**Current limitation:** The transcript exposed in the user's console output has segment-level timestamps, so reviewed drawing actions are subdivided within those segment windows. The plan does not claim forced word-level alignment.

## D-003 — Validate mathematics independently
**Decision:** Check the computed answer and intermediate numeric steps with deterministic code (SymPy where suitable).

**Reason:** Schema-valid model output can still contain an incorrect solution; math correctness must not depend solely on a generative model.

## D-004 — Render deterministically with Pillow + FFmpeg
**Decision:** Use Python drawing primitives for annotation rendering and FFmpeg to encode/mux the original narration.

**Reason:** Low setup risk, precise coordinates, frame-level timing, and transparent behavior. Remotion and Manim remain valid future options but are not necessary for the first submission.

## D-005 — Keep human review before final export
**Decision:** Treat ASR transcript, plan and final video as reviewable artifacts.

**Reason:** A student-facing explanation must not publish hallucinated text, wrong numbers, overlaps, or badly timed annotations.

## D-006 — Prefer an Apple Silicon-native transcription path
**Decision:** Auto-select `mlx-whisper` on Apple Silicon and use its multilingual small model by default.

**Reason:** The target development machine is an M2 MacBook Air. MLX avoids making the first transcription run depend on an experimental MPS backend. A multilingual model is the safe default until the language of the narration has been verified.

**Trade-off:** The model weights download on first use; the user still needs to inspect the transcript, especially numbers and mathematical terms.


## D-007 — Draw centerline pen strokes instead of revealing font glyphs
**Decision:** Replace glyph crop/reveal with a small vector stroke font (`stroke_font.py`). Each glyph contains ordered centerline paths; the renderer progressively draws each path, pauses for pen lifts and shows a moving pen tip.

**Reason:** A teacher should appear to write the notation, not reveal a pre-rendered text label. Centerline paths provide deterministic pen order and accurate mathematical characters without requiring a handwriting-generation model.

**Trade-off:** The current font is a stylized single-line print hand, not the teacher's personal handwriting. It is a visible improvement over filled glyph reveal, but future work could use a richer licensed single-line handwriting typeface or a pen-stroke model.

## D-008 — Split long spoken phases into pedagogically meaningful events
**Decision:** Split the original 31.0–47.25 second substitution event into an x-coordinate action and a y-coordinate action; split the calculation into the squared-difference, sum, square-root and final-answer stages.

**Reason:** A single long event caused the annotation to appear to crawl continuously through the middle of the video. Sub-events let the visual work follow the change in spoken reasoning and produce natural pauses between steps.

## D-009 — Normalize audio and mux in a second FFmpeg pass
**Decision:** Decode/reset the source MP3 timestamps into a temporary 48 kHz PCM WAV, render a constant-frame-rate video-only file, then mux audio in a second FFmpeg invocation.

**Reason:** This removes any dependence between Python's frame-generation throughput and audio packet scheduling, makes timestamps explicit, and permits independent stream QA. The video/audio stream-duration difference is under one 24 fps frame.

**QA:** `verify_media.py` compares decoded source and output audio windows at 7 points, including 40s and 45s. The current export has zero measured offset and normalized correlation above 0.9997 (AAC compression explains why it is not exactly 1.0).


## M2 planner provider — Google Gemini free tier

**Decision:** Use the Google Gen AI Python SDK (`google-genai`) with `gemini-3.8-flash` as the default multimodal planner.

**Reason:** The user has no budget for paid API calls. Google's current Gemini API pricing page lists free-tier input and output tokens for Gemini 3.8 Flash, subject to rate limits and availability. The model accepts image input and supports schema-constrained JSON responses.

**Implementation:** Send the slide as an image Part and the OCR/ASR bundle as text. Gemini returns a compact flat event DTO with a MathInk expression DSL. `math_expression_parser.py` compiles `sqrt{...}`, `frac{...}{...}`, `^` and `_` locally into the recursive semantic MathInk tree. Gestures refer to exact OCR text; Python derives their geometry from OCR bounding boxes. Local code validates every child structure, supported glyph, time, transcript phrase, event reference and canvas coordinate before renderer validation. A schema-flattening failure triggers one retry in JSON mode without a response schema, followed by the same strict local validation.

**Reason for the change:** The first live Gemini request failed with `Limits exceeded while trying to flatten schema. Schema is too complex to process.` The earlier provider schema recursively referenced `math_node` from multiple child properties and included many nullable/optional fields. Google's SDK documentation notes recursive references are unrolled only to a limited degree, and its structured-output guidance recommends simplifying complex schemas. A flat event schema avoids recursive provider-side compilation while preserving semantic math trees inside our own application. See `docs/GEMINI_SCHEMA_LIMIT_FIX.md`.

**Privacy trade-off:** Google states that free-tier submitted content may be used to improve its products. Do not upload private student information or teacher material without permission.

**Verification boundary:** Unit tests validate local schema handling and normalization. A live model request must still be run by the user with their own key, and every generated plan remains subject to teacher review.

## D-010 — Resolve annotation gestures from OCR targets

**Status:** Accepted

**Context:** Annotation gestures must work across different teacher slides. Hardcoded pixel coordinates or model-invented geometry would make plans brittle and lesson-specific.

**Decision:** The planner supplies a semantic gesture action and exact target text. Local code resolves that text to OCR geometry and constructs the gesture. Highlighting is rendered progressively; freehand paths may include point-aligned pressure values. Circle variation is deterministic so the same inputs produce reproducible geometry.

**Compatibility:** Pressure is optional. Existing path plans without pressure values use uniform stroke thickness.

**Validation:** Target geometry must be finite and within the canvas. Highlight opacity and color are constrained, and pressure arrays must align with path points and remain within the supported range.

**Consequences:** Gesture plans are more reusable and locally testable, while OCR quality and target matching remain important sources of uncertainty. A valid plan still requires teacher review.

## D-011 — Preserve the existing annotation JSON for submission

**Status:** Accepted for the submission freeze

**Context:** The existing recovered lesson plan contains five events: four mathematical writing events and one path gesture. Its validation and Gradio rendering have been verified. The plan contains no highlight action, so the renderer correctly produces no highlight for that particular plan. A fresh Gemini request was unavailable during the final UI test because no API key was configured.

**Decision:** Keep the existing JSON structure and event content unchanged for this submission. Do not inject highlight events or redesign the schema as a last-minute change. The renderer should draw only the annotations explicitly present in a reviewed plan; it must not invent teaching content.

**Verification:** The recovered plan passed structural validation and transcript alignment. The numeric evidence audit found no unavailable numeric evidence. The teaching-coverage audit still reports 10 uncovered mathematical words across three spans; teacher review remains required and the warnings are retained.

**Trade-offs:** This preserves the known working JSON contract and avoids introducing unreviewed annotations during the submission freeze. It also means this reference lesson does not demonstrate the highlight renderer, even though highlight rendering is implemented and tested separately.

**Future work:**
- Teach the Gemini planner to suggest OCR-targeted highlights only when the narration and slide context justify them.
- Let teachers add, edit, approve, or reject highlight events through visual controls rather than raw JSON alone.
- Add a visual annotation timeline and in-context preview.
- Evaluate planner accuracy and teaching coverage on multiple unseen lessons.
- Consider a versioned, more teacher-friendly annotation representation after the current submission baseline is secured.
