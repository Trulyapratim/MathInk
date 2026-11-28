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

## M3 — Teacher review UI (next)

- [ ] Build a Gradio upload workflow for image and audio.
- [ ] Show transcript, OCR regions and annotation timeline.
- [ ] Allow edit/delete/timing changes for individual annotations.
- [ ] Preview and regenerate the MP4 using original narration.
- [ ] Provide downloadable video and QA report.

## Important current scope boundary

M2 makes perception and draft planning input-driven. It does not mean every arbitrary lesson is guaranteed to render correctly: the MathInk glyph set and renderer event types are limited, and a teacher must review AI-generated mathematical content and placement. The Gradio interface is still M3.
