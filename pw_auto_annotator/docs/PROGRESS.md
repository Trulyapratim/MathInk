# Build tracker — MathInk Studio

**Product direction:** A teacher uploads a question/background image and their original narration. MathInk analyses the lesson, proposes a teacher-reviewable annotation plan, then renders a student-ready MP4. Original teacher audio remains unchanged and is the source of truth.

## M0 — PW assignment prototype (completed)

- [x] Inspect the assignment, question image, narration and reference video.
- [x] Transcribe narration on the user's Apple Silicon Mac and review mathematical phrase anchors.
- [x] Verify the supplied distance answer (5 units, option C).
- [x] Extract a teacher-derived glyph bank from the supplied reference video and document synthesized fallbacks.
- [x] Implement semantic math layout for radicals, vincula, fractions, fences, superscripts and subscripts.
- [x] Build the reviewed 11-event timeline for the supplied distance-formula lesson.
- [x] Render the complete lesson with original narration.
- [x] Validate MP4 decoding and audio timing.
- [x] Confirm FFmpeg 9 compatibility using `-fps_mode cfr`.

## M1 — Configurable media paths / CLI (user-verified)

- [x] Add `main.py` with explicit `--image`, `--audio`, `--plan` and `--output` arguments.
- [x] Remove implicit media-path defaults from the render entry point.
- [x] Preflight checks: files, image aspect ratio, audio duration and semantic plan validation.
- [x] Preserve original teacher audio; no enhancement or source-audio replacement.
- [x] Add `--check-only` mode for fast preflight validation.
- [x] Add CLI input-validation tests.
- [x] User ran the M1 CLI on their Mac and received `INPUT CHECK PASSED`, 11 valid events and zero duration difference.

## M2 — Automatic input analysis and plan drafting (Gemini provider integrated; live API test pending)

- [x] Add `prepare_lesson.py` for arbitrary image/audio paths.
- [x] Run OCR and retain word bounding boxes.
- [x] Run Whisper ASR and retain segment/word timestamps.
- [x] Create `analysis_bundle.json` with image dimensions, audio duration, OCR and transcript.
- [x] Add multimodal Gemini planner using the slide image plus OCR/ASR data and a compact flat event schema.
- [x] Compile compact expression notation locally into semantic MathInk structures (radicals, fractions, superscripts, subscripts).
- [x] Add local rejection for unsupported glyphs, out-of-canvas paths, invalid timing, event references and transcript phrases not found in ASR text.
- [x] Mark AI output `needs_teacher_review` and preserve the original audio.
- [x] Add M2 tests for flat schema, expression parsing, OCR-derived gestures, radical continuation and JSON-mode fallback; 46 tests pass locally after schema fix.
- [ ] User installs optional AI dependencies and runs the first new-lesson OCR/ASR pipeline on the Mac.
- [ ] User reruns live Gemini draft generation after the schema-flattening fix.
- [ ] Evaluate a second unseen question/audio pair and review accuracy before calling the planner production-ready.

## M3.2 — OCR-targeted gestures and progressive rendering (implemented)

- [x] Add OCR-targeted underline, circle, and highlight annotation actions.
- [x] Derive gesture geometry from OCR target text and bounding boxes rather than fixed lesson coordinates.
- [x] Add progressive translucent highlighting and pressure-aware freehand paths.
- [x] Keep legacy path plans compatible when pressure data is absent.
- [x] Validate gesture targets, canvas bounds, opacity, color, and pressure values.
- [x] Verify structural synchronization for staged radical terms.
- [x] Render and visually review a 9-event integration lesson using the original narration.
- [x] Record a successful local regression run: 73 tests passed on 28 November 2026.

The integration video is a test artifact, not a claim that every unseen lesson is automatically correct. Its quality report flags four potentially uncovered narration spans for teacher review. The integration plan was assembled offline; it does not demonstrate live AI planner quality.

## M3 — Teacher review UI (next)

- [ ] Build a Gradio upload workflow for image and audio.
- [ ] Show transcript, OCR regions and annotation timeline.
- [ ] Allow edit/delete/timing changes for individual annotations.
- [ ] Preview and regenerate the MP4 using original narration.
- [ ] Provide downloadable video and QA report.

## Important current scope boundary

M2 makes perception and draft planning input-driven. It does not mean every arbitrary lesson is guaranteed to render correctly: the MathInk glyph set and renderer event types are limited, and a teacher must review AI-generated mathematical content and placement. The Gradio interface is still M3.

## Submission verification — 29 November 2026

- [x] Started the Gradio application locally and tested the Create lesson workflow.
- [x] Tesseract OCR completed on the supplied slide: 24 OCR tokens.
- [x] MLX Whisper transcribed the original 70.805-second narration with word-level timestamps across 9 chunks.
- [x] Created the lesson analysis bundle successfully.
- [x] Confirmed that fresh Gemini planning did not run because `GEMINI_API_KEY` was unavailable; no live API success is claimed for this run.
- [x] Restored an existing Gemini-generated five-event draft through the Review and export tab without rerunning OCR, ASR, or Gemini.
- [x] Structural validation passed; transcript alignment passed for all 5 events; numeric evidence audit found no unavailable numeric evidence.
- [x] Gradio rendered the recovered lesson to MP4: 4000x2250, 24 fps, H.264/AAC, approximately 70.805 seconds.
- [x] Teacher approval was explicitly checked in the UI before rendering.

**Quality advisory:** the teaching-coverage audit detected 61 mathematical words, with 41 referenced by events and 10 already visible on the slide. It flagged 10 uncovered mathematical words across three spans: 14.10–15.34s (`distance 2`), 25.96–29.44s (the Z-coordinate explanation), and 46.56–47.24s (`under root`). These findings remain visible in the quality report; the project does not claim complete teaching coverage.

**Plan-preservation decision:** the existing five-event JSON was deliberately left unchanged. It contains four `write_math` events and one `paths` event, with no highlight action. The application renders the actions present in the plan; it must not invent additional teaching annotations. The absence of a highlight in this particular video is therefore expected, not evidence that the highlight renderer failed.

The Gradio recovery render is an end-to-end application test artifact. The authoritative assignment deliverable remains `output/PW_MathInk_Final_Annotated_Video.mp4`, documented in `output/OUTPUTS_README.txt`. The recovery render does not replace that 11-event package video.
