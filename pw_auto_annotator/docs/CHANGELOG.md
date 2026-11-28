# Changelog

## 2026-11-28 — M1: configurable media paths

- Added `main.py` as the stable input-driven CLI entry point.
- Added explicit image, audio, reviewed-plan and output path arguments.
- Added input preflight: file checks, image/plan aspect-ratio compatibility, source audio/plan duration compatibility and semantic plan validation.
- Added `--check-only` mode.
- Made renderer media and plan arguments explicit rather than relying on bundled media defaults.
- Updated `run_final.sh`: no-argument execution reproduces the supplied PW assignment; argument mode accepts an explicit reviewed plan and media files.
- Added unit tests for input validation.
- Reaffirmed original teacher narration as the source of truth; no audio enhancement is performed.
- Documented that arbitrary-lesson plan generation and the teacher upload/review UI remain future milestones.

## 2026-11-28 — M0: MathInk assignment candidate

- Implemented semantic math layout and reference-conditioned handwriting rendering.
- Built the reviewed 11-event distance-formula lesson plan.
- Added validation, regression tests and FFmpeg 9-compatible output muxing.

## 2026-11-28 — M2 automatic input analysis and draft planner

- Added `prepare_lesson.py` to run OCR, ASR and audio/image metadata extraction for explicit image/audio inputs.
- Added `generate_mathink_plan.py`, a multimodal Structured Outputs planner that receives the slide image and OCR/ASR bundle and emits semantic MathInk events.
- Added local planner checks for source phrases, glyph support, event references, path bounds and layout bounds.
- Added `requirements-ai.txt` for optional OpenAI SDK dependency.
- Updated README, setup and architecture documentation.
- Original teacher audio remains unmodified; all generated annotation plans require teacher review.
- Added five M2 planner tests; complete suite now has 31 passing tests.

## M2 planner fix — staged radicals
- Support an intentional open radical as a two-event teacher gesture (`sqrt_open`, with backward-compatible normalization of `sqrt{ }`).
- Keep truly empty `sqrt{}` and empty fraction groups invalid.
- Teach the renderer to draw a radical hook first, then append the radicand and extend the vinculum.
- Preserve empty `expression` for OCR-derived circle/underline gestures.
- Added integration coverage for Gemini's observed e1/e2/e5 event pattern.

## Gemini staged-radical compatibility
- Treat `d=sqrt{ }` as an intentional open radical gesture and compile it to `radical_open`; the preferred planner notation is `sqrt_open`.
- Render the radical hook first, then append the radicand and extend the vinculum when the next spoken segment arrives.
- Keep truly empty `sqrt{}`, empty fractions, and empty parentheses invalid.
- Confirm `circle`/`underline` events may have an empty math `expression`; their geometry comes from OCR `target_text`.
- Full regression suite: 54 tests passing.
