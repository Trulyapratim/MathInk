# Revised renderer decision

## Decision

Stop using the old string-to-stroke-font renderer for mathematical content. Replace it with a semantic MathInk IR + math layout + handwriting trajectory backend.

## Why

The current output is visibly wrong even though its strokes animate: the implementation treats a formula as a left-to-right character string. That necessarily puts `sqrt`, `^2`, and subscripts on the baseline and gives fractions no vertical structure. Per-character jitter cannot recover a teacher's pen behavior.

## Chosen MVP path

1. Use the supplied reference video to calibrate ink style and a small symbol-trajectory bank.
2. Represent math using the `math_ink_plan.json` AST, never a plain expression string.
3. Lay out fractions, radicals, superscripts, subscripts and fences in 2D.
4. Schedule stroke-level pen-downs and pen-lifts against audio phrase anchors.
5. Render only the annotation overlay and composite it on the source slide at the actual PDF page aspect ratio (16:9), without stretching.
6. Verify the result against the reference at key transition timestamps.

## Backend research

- PEN-SIMULATOR is the most relevant ready-made technical experiment because it maps LaTeX to sketch trajectories and integrates math layout plus handwritten character sources. Its GPL-3.0 license and build/data requirements must be accepted before integration.
- Google MathWriting is useful for understanding online mathematical ink and math layout, but the dataset license is non-commercial/share-alike; do not bundle it in a student-facing product without permission.
- Longhand has an elegant text-to-stroke architecture, but its repository documents unlicensed model weights and research-only training data, and it does not solve mathematical layout on its own.

## Explicit non-goals for this submission

- Do not claim to reproduce a real teacher's exact handwriting from a single short sample.
- Do not fake pen physics with a moving dot over a monospaced path font.
- Do not turn spoken words into labels unless the teacher would naturally write them.
- Do not render text fallbacks for unsupported math symbols; fail validation instead.


## Source aspect ratio

The source `QuestionPPT.pptx.pdf` page geometry is 960×540 points (16:9). The render uses a 1280×720 background raster regenerated directly from that PDF page.
