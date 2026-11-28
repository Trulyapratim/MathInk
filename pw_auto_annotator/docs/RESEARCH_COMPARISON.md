# Research comparison for the interview

## Speech recognition and timing

| Option | Strength | Limitation | Decision |
|---|---|---|---|
| MLX Whisper | Local Whisper transcription designed for Apple Silicon; API supports word timestamps | Model weights download on first run; still needs human correction of numbers/math terms | **First choice on the M2 Mac**; use the multilingual small model until narration language is confirmed |
| faster-whisper | Local transcription; word timestamps; VAD; CTranslate2 implementation can run efficiently on CPU/CUDA | Not a guarantee of phoneme-perfect timing; model download is required; speed depends on hardware | Cross-platform fallback; use CPU int8 or supported GPU device |
| WhisperX | Aligns a supplied transcript to audio using phoneme alignment; has word-level timestamps, VAD and optional diarization | More dependencies; alignment models are language-specific; diarization is unnecessary for one teacher | Use when MLX/faster-whisper timestamps drift or tighter phrase alignment is needed |
| OpenAI gpt-transcribe | Current recommended OpenAI model for transcribing completed recordings; file endpoint accepts MP3 and common formats | The current guide documents word timestamps through the legacy `whisper-1` integration; the replacement model's guide does not offer the same dedicated word-timestamp output | Use for transcript quality if an API key is available, then align externally if precise times are needed |

The current source-to-render workflow should treat transcript text and alignment as distinct artifacts. ASR answers “what was said”; forced alignment answers “when was each supplied word said.” MLX Whisper is the first backend for this M2-based build; faster-whisper remains a portable fallback. Neither guarantees that a spoken formula was interpreted correctly, so the transcript should be reviewed against the audio.

## Video rendering

| Option | Strength | Limitation | Decision |
|---|---|---|---|
| Pillow + FFmpeg | Direct frame control, easy image/audio muxing, deterministic, minimal moving pieces | Need to implement drawing and timeline logic ourselves | Chosen for deadline and transparent engineering |
| Remotion | React composition, frame-based rendering, interpolations, browser/client rendering and server-side rendering | Adds Node/React/browser render setup; less direct fit for the existing Python media pipeline | Good future option for an interactive editor, not required for the first deliverable |
| Manim | Excellent mathematical objects, formula layout, `Write` animations and diagrams | Strongly typeset/math-animation aesthetic rather than pen strokes over a teacher's static slide | Good extension for graph/geometry-heavy explanations, not first renderer |

## LLM output discipline and provider decision

The active M2 planner uses Google Gemini through the `google-genai` SDK. The model receives the slide image and OCR/ASR bundle, and returns a schema-constrained JSON draft. Google's Structured Outputs documentation supports JSON Schema, including recursive structures when recursive references are optional/non-required. MathInk additionally validates the required child structure locally because a valid schema response does not prove mathematical correctness. Therefore we still check timestamp bounds, coordinate bounds, supported glyphs, source-phrase alignment and maths independently.

The selected default is `gemini-3.8-flash`, which Google's current pricing page lists with free-tier input and output tokens subject to usage limits. The trade-off is that Google may use free-tier submitted content to improve its products; only authorized teaching assets should be uploaded.


## Handwriting and mathematical-ink research

The key product change is from string animation to structured mathematical ink. The renderer must understand the two-dimensional structure of each expression (radicals, vincula, fractions, superscripts, subscripts, fences and arrows) before scheduling pen actions. A handwritten font is not an adequate substitute for this.

| Candidate | What it contributes | Important constraint | Decision for this assignment |
|---|---|---|---|
| [PEN-SIMULATOR](https://github.com/xuguodong1999/pen-simulator) | Converts LaTeX/math expressions into sketch/handwriting trajectories; integrates MathJax layout and exposes Python callbacks for trajectories | GPL-3.0 project; native C++/CMake/Node build; integrated character datasets have separate terms | Strong future benchmark/backend candidate. Not installed or benchmarked in this build, so not a runtime dependency |
| [Google MathWriting](https://github.com/google-research/google-research/tree/master/mathwriting) | Online handwritten math expressions with InkML spatial strokes and relative time | CC BY-NC-SA terms; not automatically suitable for commercial/student-facing deployment | Useful research/evaluation data; do not bundle into production without rights review |
| [CROHME 2023](https://zenodo.org/records/101ಂಟ) | Online handwritten mathematical expressions with InkML traces and LaTeX/MathML representations | Check the specific release license and component dataset provenance before use | Research candidate, not included as model training data |
| Supplied PW sample (`1.mov`) | Exact handwriting style used by the reference teacher for this assignment | Fixed camera and only a small set of visible symbols; gives pixels over time, not original tablet pen telemetry/pressure | Chosen source of actual glyph exemplars and pixel-first-appearance timing |

### What we implemented instead of pretending we had a general handwriting model

- A stable opening frame is used as a clean-board reference; later frames are differenced to isolate teacher-added dark ink in a manually selected writing ROI.
- A small curated glyph bank is cut from the resulting ink layer. Repeated letters/digits/operators have multiple source examples where the sample contains them.
- The current MathInk renderer reuses actual teacher ink for available symbols and labels missing symbol paths as synthesized. The supplied sample does not show every required distance-formula symbol (notably `x`, `y`, `+`, `5`, and `9`).
- A semantic tree controls layout. A radical consists of a hand-drawn hook plus a separate vinculum; a fraction is numerator + bar + denominator; scripts are positioned relative to the baseline.
- The extracted sequence is a frame/pixel reveal proxy, not the teacher's true pen-coordinate/pressure signal.

No public, commercially usable dataset specifically matching this exact Indian classroom teacher's writing style has been verified in this search. The sample itself is the most direct style reference; a production service should calibrate per teacher rather than claim one universal Indian handwriting.
