# Interview notes — engineering decisions for MathInk

## One-sentence summary

I separated speech understanding, pedagogical planning, mathematical layout, handwriting/pen rendering, validation and video encoding. The model proposes *what* to write and *when*; a deterministic MathInk renderer turns semantic math into ordered ink strokes.

## Why the first handwriting renderer was rejected

The initial renderer revealed generic font/centerline characters. It technically animated text but did not resemble a teacher thinking and writing. It also represented mathematical symbols as plain text (`sqrt`, caret powers and inline coordinate digits), which is the wrong representation for mathematical writing. We did not keep patching the old font; we changed the intermediate representation and renderer.

## Why analyze the provided sample directly?

The sample is the only teacher-style reference actually supplied in the assignment. I extracted its dark ink by comparing each frame against a clean background, then saved the first-visible time per pixel. This provides writer-specific glyph exemplars and approximate reveal order without claiming access to the teacher's original pen telemetry. Multiple crops of repeated characters are used to avoid identical bitmap stamping.

## Why a semantic math representation?

The same visual expression can contain different two-dimensional structures:

- Radical: a hook + vinculum that spans the radicand.
- Superscript: a smaller symbol raised above the baseline.
- Subscript: a smaller symbol lowered relative to the base.
- Fraction: numerator, bar and denominator placed vertically.
- Brackets: delimiters sized and placed around a body.

These cannot be laid out reliably as a plain string. The MathInk AST makes them explicit, which makes the result inspectable, testable and independent of the LLM provider.

## Why not use PEN-SIMULATOR immediately?

PEN-SIMULATOR is technically relevant because it converts LaTeX into sketch trajectories and supports mathematical layout. However, it is GPL-3.0, requires a native C++/CMake/Node build and separate handwriting data assets. It was not compiled or benchmarked in the current environment, so integrating it blindly would add a new high-risk dependency. It remains the next candidate for a controlled comparison. Google MathWriting provides InkML human strokes, but its CC BY-NC-SA license is not appropriate to silently bundle in a commercial deployment.

## Honest limitation of style matching

The supplied reference contains examples such as `d`, `s`, `t`, `v`, several digits, brackets, equality/minus, implication and superscript 2. It does not contain every symbol needed for the distance formula, notably lowercase `x`, `y`, plus, 5 and 9. Those missing characters are hand-authored matching paths. The prototype cannot claim to reproduce the exact same teacher's complete handwriting from one short sample. A production version should have per-teacher style calibration, or a selectable library of licensed handwriting styles.

## Why the current video is only a prototype

The new engine has been demonstrated on the formula segment (15.45–24.30 seconds) with the original corresponding audio. It has not yet been applied to every line of the full lesson. The previous full-length video used the rejected text/centerline writer and should not be submitted as the final result.

## Testing and evaluation

- Validate MathInk AST nodes and reject raw `sqrt` / caret notation.
- Validate all action times against transcript/audio duration.
- Independently validate the distance answer and option.
- Compare source and output audio duration/sample count for full renders.
- Review the complete output at every formula transition, not merely rely on FFmpeg exit code.
- Ask a student/teacher to assess whether the marks appear when a teacher would naturally write them, and whether the working is legible without visual clutter.

## Full MathInk lesson implementation (28 November 2026)

The full 70.8-second narration was ported to an 11-action deterministic MathInk timeline. The plan includes:

- brief underlines beneath the two given coordinate pairs;
- the general 2D distance formula;
- a z-coordinate term appended to the existing radical, with the vinculum extended;
- x-substitution and y-substitution as two separate narration-aligned gestures;
- `√(3²+4²)`, `√(9+16)`, then `√25` as progressive arithmetic steps;
- `d = 5`, followed by a circle around the printed C option.

The 3D and y-substitution additions use an append-to-radical operation. This avoids redrawing a whole equation and gives the renderer an explicit place to extend the horizontal radical bar. The final written mathematical result is `d = 5`; the unit is already visible in the printed correct option, avoiding an artificial synthetic `units` word from incomplete glyph coverage.

The renderer precomputes cumulative completed annotation layers. This reduced repeated alpha-compositing work during a 24-fps full-length render. Video rendering and audio muxing are separate stages. The original narration is muxed from t=0; the final decoded audio was compared with the source around 39 seconds and showed 0.000-second best alignment (correlation 0.9999).

## Final automated verification

- 21 regression tests passed.
- 11 timeline events passed semantic/time/path validation.
- Full H.264 video decode passed.
- Video: 1280×720, 24 fps, 70.791667 seconds.
- Audio: AAC, stereo, 48 kHz, 70.805 seconds.
- Full project QA report: `docs/FINAL_QA_REPORT.md`.

## Remaining honest limitation

The current event timings are segment-level/manual anchors. A full forced-word alignment has not been implemented. The full video has been frame-reviewed at selected timestamps, but an uninterrupted human playback review and a genuine screen recording of the run remain before submission.
