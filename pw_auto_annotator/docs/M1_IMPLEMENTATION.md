# M1 implementation note — configurable media paths

## Goal

Turn the existing assignment-specific renderer into a callable command-line pipeline that receives explicit media paths instead of silently reading fixed files from `assets/`.

## New entry point

`main.py` accepts:

- `--image`: question/background image.
- `--audio`: original teacher audio; passed through without enhancement.
- `--plan`: reviewed MathInk JSON plan for that lesson.
- `--output`: destination MP4.

Optional flags: `--fps`, `--preset`, `--crf`, `--duration-tolerance`, and `--check-only`.

## Preflight contract

Before rendering, the CLI verifies:

1. Image, audio and plan paths exist.
2. The image can be decoded and its aspect ratio matches the plan canvas.
3. `ffprobe` can read the audio duration.
4. Audio duration matches `plan.audio.duration_seconds` within 0.25 seconds by default.
5. `validate_math_ink_plan.py` accepts the plan's semantic math nodes, event references, time bounds and path bounds.

After rendering, FFmpeg decodes the complete output file as an integrity check.

## Reproducible modes

- `./run_final.sh`: rebuilds the bundled PW distance-formula plan, runs tests, renders the bundled example and verifies it.
- `./run_final.sh --image ... --audio ... --plan ... --output ...`: runs tests and calls the same renderer using explicit paths.
- `python3 main.py ... --check-only`: validates inputs and plan without rendering.

## Scope boundary

This milestone generalizes file I/O, not semantic lesson understanding. The bundled 11-event plan remains specific to the supplied PW question and its narration. A different lesson must have its own reviewed plan. The CLI checks format/geometry/duration compatibility, not whether the plan's mathematical content correctly corresponds to the new recording. Automatic ASR/OCR-to-MathInk planning and a teacher review UI are future milestones.

## Verification performed for M1

- Unit suite: 26/26 tests passed.
- Preflight check passed for bundled 1280x720 question, 70.848-second original audio and 70.805-second plan.
- Full end-to-end render through `main.py` completed: 1699 frames, 1280x720, 24 FPS.
- Final MP4 decode check passed.
- M1 CLI render SHA-256 matched the canonical bundled final MP4 byte-for-byte.
