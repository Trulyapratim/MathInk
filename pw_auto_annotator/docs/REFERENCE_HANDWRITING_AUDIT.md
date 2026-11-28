# Reference handwriting audit — PW sample `1.mov`

## Why the previous renderer missed the target

The previous `stroke_font.py` represented every annotation as a sequence of generic centerline glyphs laid out as a single string. `sqrt`, `^2`, and `x2` were ordinary characters, so the rendered output literally wrote `sqrt` and inline carets/digits. Small deterministic jitter did not make the result look like a human teacher; the repeated geometric glyph shapes, fixed advances, shared baseline, blue ink, heading labels, and linear reveal remained visibly computer-generated.

The sample is not a text animation. It is a recording of mathematical ink being written in a natural order.

## Observations from the supplied human reference

Reviewed the full progression from the supplied `1.mov`, including frames around 35, 45, 55, 65, 75, 85 and 95 seconds, plus a difference mask between the clean slide and the final annotated slide.

The sample's writing behavior includes:

1. **Dark, thin, slightly variable ink.** Handwritten strokes are close to black, with mild pressure/width variation and natural joins. The supplied sample does not use a blue typeface or decorative heading hierarchy.
2. **Two-dimensional mathematical layout.** `v = ds/dt` is a stacked fraction: `ds` above a horizontal bar and `dt` below. This cannot be represented faithfully by a linear text string.
3. **Raised powers.** The powers in `3t²` are placed above the writing baseline and are visibly smaller than the main expression.
4. **Natural character geometry.** Baselines, slant, spacing and character shapes vary slightly. Letters are not monospaced and are not identical geometric templates.
5. **Pen-lift rhythm.** The teacher completes a stroke, lifts, moves to another part of the expression, and continues. A character-wise left-to-right reveal is not equivalent to this.
6. **Reasoning gestures.** The teacher writes a derivative, an implication arrow, a transformed equation on the next line, factorizes, branches to two cases with arrows, and boxes the final value.
7. **Board composition.** The working occupies available blank space while the question and options remain visible. The teacher does not add artificial section titles such as “Distance formula (2D):”.

This is evidence about the supplied reference teacher's style, not a claim that every Indian teacher writes identically. The notation profile should be configurable by teacher/subject and should use the supplied reference as its style exemplar.

## Notation policy for this assignment

The narration says “under root”. The visual output must use a mathematical radical, not the letters `sqrt`:

- Radical: a hand-drawn hook/check stroke followed by a horizontal vinculum that spans the radicand.
- Powers: raised superscript nodes, e.g. `²`, not `^2` on the baseline.
- Coordinates: subscript nodes, e.g. `x₂`, `x₁`, `y₂`, `y₁`.
- Fractions: numerator, fraction bar, denominator as separate layout nodes.
- Grouping: handwritten parentheses where appropriate; do not substitute square brackets merely to make the string easy to render.
- Arrows, underlines, circles and boxes are visual actions, not text glyphs.

## Expected visual sequence for the supplied narration

1. Highlight the two coordinates in the question.
2. Write the 2D distance formula with a true radical and superscript squares.
3. Add the teacher's spoken 3D extension as a mathematical term, not as a prose label.
4. Substitute the values with subscripted coordinates and raised powers.
5. Simplify to `√(3² + 4²)`.
6. Continue to `√(9 + 16)`.
7. Continue to `√25`.
8. Write `d = 5 units` and circle option C.

Do not place all stages on one baseline. Use successive lines and natural pen lifts, preserving legibility and the question image.

## New architecture: MathInk IR, not text strings

The planner must emit semantic math nodes and separate drawing actions. The renderer must never be asked to infer math layout from plain prose.

Supported nodes for the MVP:

- `row`: ordered expression elements
- `symbol`: one mathematical symbol/letter/digit
- `operator`: `=`, `+`, `−`, `⇒`
- `fence`: paired parentheses/brackets around a body
- `fraction`: numerator / fraction bar / denominator
- `radical`: root hook + vinculum + radicand
- `superscript`: base plus raised script
- `subscript`: base plus lowered script

Supported timed actions:

- `write_math`: render a semantic expression to ordered pen strokes
- `underline`, `highlight`, `arrow`, `circle`, `box`
- `pen_lift` / pause intervals between natural writing gestures

Each action must carry a source audio phrase and start/end anchor. The planner can choose the action sequence; the layout engine owns coordinates; the handwriting backend owns the pen paths; FFmpeg only packages the rendered frames and source audio.

## Writer backend research and selection

### Candidate: PEN-SIMULATOR

The repository describes itself as converting LaTeX mathematical expressions into sketching trajectories/vector elements. Its feature list includes MathJax layout and handwriting sources including SCUT-IRAC COUCH and CROHME2023; it exposes Python bindings and drawing callbacks for lines, SVG paths and fallback text. This is much closer to our problem than a generic handwriting font. It is GPL-3.0, requires a CMake/Ninja/Node build, and its data assets have their own terms. It is the strongest technical candidate for a controlled experiment, but must be pinned, built and license-audited before becoming a production dependency.

### Candidate: Google MathWriting

MathWriting provides online handwritten mathematical expressions as InkML with normalized LaTeX labels. The human samples were written with touchscreen/digital pen input; the project also provides synthetic data. It is valuable for research/evaluation of math-ink layout and recognition. The dataset's non-commercial/share-alike terms mean we should not silently bundle it in a student-facing production product without obtaining the required permissions.

### Not selected: Longhand / generic Graves handwriting

Longhand demonstrates a useful architecture for generating timed pen strokes and rendering them as animated SVG. However, its repository explicitly notes that some shipped handwriting model weights are unlicensed and that the Graves weights descend from research-only IAM-OnDB. It is also a general text handwriting model, not a mathematical layout engine. Do not make it the core production dependency without rights clearance and separate math-layout support.

### Immediate submission strategy

Use the PW-provided sample as the style reference and build a small style-conditioned pen-stroke bank for the symbols required by this lesson. For any missing symbols (notably `x`, `y`, `+`, and the radical), author matching hand-drawn stroke primitives. Keep a semantic MathInk IR so the handwriting backend can be replaced by PEN-SIMULATOR later without changing transcription, planning or timing.

This is a deliberate scope choice: a reference-conditioned MVP with explicit coverage is safer than adopting an untested C++ dependency the night before submission.

## Acceptance criteria before another MP4 is called final

- No visual `sqrt`, `^2`, `x2`, or `y2` fallbacks.
- Every radical has a visible hook and a bar spanning its full radicand.
- Every fraction is vertically arranged, never written with a slash unless the teacher actually writes a slash.
- Powers/subscripts are placed relative to a baseline.
- No prose heading that the teacher did not say/write.
- Ink color/weight and line layout are calibrated against the supplied sample.
- Strokes are revealed in pen order, with natural pen lifts and non-uniform speed.
- The actual supplied PDF page is 960×540 points (16:9); render from that source geometry and never stretch the slide.
- Source narration duration and output audio sample count remain unchanged.
- QA includes frame inspection at every equation transition, not only successful FFmpeg decoding.


## Source geometry correction

The page geometry was checked directly from `QuestionPPT.pptx.pdf` with PyMuPDF: 960×540 points, which is 16:9. A UI preview had displayed the page in a 4:3 viewer area; that display shape must not be mistaken for the source aspect ratio. The active `assets/question_bg.png` is now rendered directly from the PDF at 1280×720.
