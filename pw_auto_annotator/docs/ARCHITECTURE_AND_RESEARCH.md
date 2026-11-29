# Architecture and research notes — PW Automated Annotation

## 1. Assignment interpretation

The screening assignment asks for two inputs: (1) a static question/background image and (2) teacher narration audio. The system must create an annotation layer consisting of pen strokes, highlights, labels and drawings synchronized with the audio. The submission asks for the resulting video and either a tool link or a screen recording of the script/process. Evaluation emphasizes how natural the video looks to students and whether the candidate understands the pipeline.

The supplied reference video demonstrates progressive handwritten working over a fixed PW question slide. The supplied target slide is a 16:9 question: find the distance between A(1,2) and (4,6), with the correct choice (C) 5 units. OCR on the extracted 1920x1080 slide returns readable text with high confidence and useful bounding boxes for the answer choices.

## 2. Proposed pipeline

```text
Question image ──> OCR + layout extraction ──────────┐
                                                    │
Narration audio ──> ASR ──> word/segment timestamps ─┤
                                                    v
                                      Semantic annotation planner
                                      - infer explanation steps
                                      - map phrases to visual actions
                                      - assign normalized coordinates
                                      - produce typed JSON events
                                                    │
                                                    v
                                      Validation + human review
                                      - math checks (SymPy where possible)
                                      - timing bounds and ordering
                                      - coordinate bounds / collision checks
                                      - inspect transcript and preview
                                                    │
                                                    v
                                      Deterministic renderer + FFmpeg
                                                    │
                                                    v
                                         MP4 with original narration
```

### Separate responsibilities

1. **Perception:** read the question, options, diagrams, and available blank area. Tesseract is a practical local OCR baseline for clean slides. For diagrams or low-quality scans, add a vision model; never rely on OCR alone for geometry.
2. **Speech:** transcribe the narration and retain timestamps. On the target M2 Mac, start with `mlx-whisper` and its word timestamp option; `faster-whisper` is the portable fallback. `WhisperX` adds forced alignment for more accurate word timing, but has more dependencies and language-specific alignment model requirements.
3. **Pedagogical planning:** turn the transcript into ordered teaching steps (identify givens, introduce formula, substitute values, simplify, conclude). Each visual event should cite the phrase/segment that triggered it.
4. **Validation:** check the answer and transformations separately from the LLM. For math problems, SymPy can verify arithmetic/algebra when the expression is machine-readable. Validate time bounds, canvas bounds, and event ordering. An LLM's schema-valid JSON can still be mathematically wrong.
5. **Rendering:** deterministic frame rendering from a JSON plan. The renderer should not call an LLM. The same plan and assets should always yield the same video.
6. **Review:** provide a quick timeline/preview for correcting transcript errors, coordinates, timing and clutter. This human-in-the-loop layer is important for student-facing reliability.

## 3. Tool choices and trade-offs

| Layer | Recommended | Why | Alternative / trade-off |
|---|---|---|---|
| OCR/layout | Tesseract + OpenCV | Local, no API key, gives text boxes on clean slides | Vision LLM handles diagrams and ambiguous layouts better but adds cost/latency and can hallucinate coordinates |
| ASR | MLX Whisper on Apple Silicon; faster-whisper elsewhere | Local deployment with word timestamps; MLX is a native fit for Apple Silicon | WhisperX provides forced alignment and diarization; heavier install, language-specific alignment constraints |
| LLM planner | Any capable model with strict JSON-schema output | Keeps reasoning separate from drawing and makes output machine-checkable | Free-form prose is hard to validate and easy to misinterpret |
| Math verifier | SymPy | Deterministic symbolic/algebraic checks | Domain-specific checks may still be required for geometry/physics diagrams |
| Renderer | Pillow + FFmpeg | Simple deterministic frame generation, precise control over image/audio muxing, no browser runtime required | Remotion is excellent for a polished React editor but adds Node/browser rendering and licensing considerations; Manim is excellent for formula/geometry animations but can look typeset rather than teacher-handwritten |
| UI | Streamlit (optional next step) | Quickly adds image/audio upload, plan review and MP4 preview | CLI + JSON is faster for first reliable demo and easier to debug |

## 4. Synchronization strategy

Do not map annotations to arbitrary fixed delays. Use:

- ASR segments to identify phrase boundaries.
- Word timestamps to locate specific terms such as “distance formula”, “substitute”, “square root”, and “five units”.
- Semantic step boundaries to decide when a visual action starts and finishes.
- Small anticipation/lag offsets: start drawing shortly before or as the teacher says the key term, and finish by the time the phrase concludes.
- Human review to correct numerical speech errors and ASR timestamp drift.

A useful event schema is:

```json
{
  "id": "step-03-substitute",
  "type": "write",
  "start": 18.4,
  "end": 24.6,
  "x": 0.39,
  "y": 0.42,
  "text": "= √[(4 − 1)² + (6 − 2)²]",
  "color": "#172554",
  "font_size": 38,
  "source_phrase": "substitute the coordinates"
}
```

The current renderer implements the drawing types needed for the first version. `source_phrase` can be added to the event schema for auditability, and the UI can display it next to each event.

## 5. Important engineering decisions

### Why not generate a whole video directly with a generative video model?

A generative video model is poorly suited to exact equations, coordinate fidelity, and repeatable synchronization. It can alter the question, miswrite numbers, or create visual artifacts. Here, the expected output is a precise instructional artifact, so a deterministic renderer is safer.

### Why not use only an LLM to decide everything?

An LLM can propose the mathematical sequence, but it should not be the only source of truth for arithmetic, timestamps, or placement. OCR, ASR, symbolic checking, schema validation and human review each catch different failure modes.

### Why use JSON as an intermediate representation?

It is model-agnostic, editable, diffable, testable and replayable. A reviewer can adjust timing or coordinates without changing rendering code. It also provides strong interview evidence of the engineering process.

### Why not start with Manim/Remotion?

Both are strong tools. Manim excels at mathematical animation but the target style is a teacher writing on an existing slide. Remotion excels at React-based video composition; for a one-weekend first submission, a smaller Python + FFmpeg stack lowers setup risk. We can add either later if the renderer becomes the bottleneck.

## 6. Risks and mitigations

| Risk | Mitigation |
|---|---|
| ASR mishears numbers/symbols | Display transcript for correction; compare with OCR of the slide; validate arithmetic |
| Timing drift | Use word alignment, then review the video while listening |
| Annotation overlaps question/options | Reserve an explicit writing region and validate all normalized coordinates |
| LLM invents a step | Require every event to reference a transcript phrase; reject unsupported annotations |
| Handwriting looks like typed text | Use ordered centerline vector paths, a moving pen-tip marker and short pen-up pauses; human-review the result |
| Over-annotation / clutter | Limit each frame to one active writing action and use highlights sparingly |
| Audio and video durations differ | Normalize MP3 timestamps, render CFR video separately, mux audio in a second pass, then compare decoded audio windows |

## 7. Further improvements after the MVP

- Add a vision model to parse diagrams and mark safe writing zones.
- Add forced alignment through WhisperX when faster-whisper word timestamps are not precise enough.
- Add a lightweight review UI (waveform + transcript + event timeline + preview).
- Upgrade the current single-line stroke font with a richer licensed handwriting typeface or learn stroke order, velocity and pressure from real teacher pen traces.
- Add regression tests: no event outside duration, no coordinate outside canvas, answer matches solver, supported stroke glyphs, output contains audio, and decoded audio/video timing remains within tolerance.
- Build a small evaluation set of 5–10 question/audio pairs and measure transcript accuracy, timing error and human-rated naturalness.

## 8. Research references

- MLX Whisper (Apple Silicon Whisper implementation): https://github.com/ml-explore/mlx-examples/tree/main/whisper
- WhisperX (word-level ASR timestamps, forced alignment, VAD and diarization): https://github.com/m-bain/whisperX
- faster-whisper (CTranslate2 Whisper implementation, word timestamps and VAD): https://github.com/SYSTRAN/faster-whisper
- OpenAI speech-to-text guide (current transcription options, file limits and timestamp support notes): https://developers.openai.com/api/docs/guides/speech-to-text
- OpenAI Structured Outputs guide (schema-constrained JSON and validation caveats): https://developers.openai.com/api/docs/guides/structured-outputs
- FFmpeg filter documentation (time-aware filter expressions): https://ffmpeg.org/ffmpeg-filters.html
- Remotion documentation (programmatic frame-by-frame React video rendering): https://www.remotion.dev/docs/the-fundamentals
- Manim Community documentation (mathematical animations and `Write` animations): https://www.manim.community/
- CairoSVG documentation (SVG to PNG/PDF conversion): https://cairosvg.org/documentation/


## M1 — Configurable media input contract (28 November 2026)

M1 introduces `main.py` as the supported CLI boundary. It accepts four explicit paths: `--image`, `--audio`, `--plan` and `--output`. Before rendering it verifies that the files exist, the image aspect ratio matches the plan canvas, the audio duration is compatible with `plan.audio.duration_seconds`, and the semantic plan passes `validate_math_ink_plan.py`. It can run in `--check-only` mode to perform preflight validation without rendering.

The renderer no longer silently assumes the bundled question image, audio file, plan or output filename; all four are passed explicitly. `run_final.sh` retains a no-argument reproducible path for the supplied PW example, and forwards explicit arguments to `main.py` when custom paths are supplied.

**Scope boundary:** M1 is configurable file I/O, not arbitrary-lesson understanding. The bundled `build_full_mathink_plan.py` and 11-event plan remain specific to the supplied distance-formula lesson. A new lesson needs a matching reviewed MathInk plan. OCR/ASR-driven planning and teacher-review UI are M2/M3 work. The original teacher audio remains unchanged.

## M3.2 — OCR-targeted gestures and progressive rendering (28 November 2026)

The renderer now supports OCR-targeted annotation gestures. The planner identifies the action and exact visible target text; local code resolves the target against OCR regions. This keeps placement input-driven and avoids lesson-specific hardcoded coordinates.

- **Highlight:** a translucent marker is revealed progressively across the target region.
- **Circle:** a deterministic, slightly irregular freehand loop is generated around the OCR target.
- **Underline/path:** paths support point-aligned pressure values, which affect stroke thickness.
- **Compatibility:** plans without pressure data retain uniform stroke rendering.
- **Validation:** gesture targets and bounding boxes are checked against the canvas; highlight opacity/color and path pressure values are range-checked.

The local integration used a 9-event reviewed test plan and the original narration. The output was rendered and visually approved, but the quality report still requires teacher review. Four potentially uncovered narration spans are advisory findings, not proof of a rendering failure. The sample lesson's coordinates, timings, and target phrases are test data—not product logic.

The live planner still needs evaluation on unseen lessons. The Gradio teacher-review interface is a separate unfinished milestone.
