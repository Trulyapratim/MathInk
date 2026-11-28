# MathInk prototype — implementation notes

## Goal

Replace the previous “reveal a text glyph” approach with an engine that represents written mathematics as two-dimensional structure and reveals actual pen-like ink in the order a teacher would write it.

## 1. Reference analysis

Input: the assignment's supplied `1.mov` sample.

The sample is a fixed-camera recording over a static question slide. `extract_reference_ink.py` uses the clean first frame as a background reference, computes a darkness/difference mask for later frames, and stores the first visible frame for each confirmed ink pixel. It generated a 12,862-pixel annotation mask in an 875×440 analysis crop at 0.5 scale. The original sample is approximately 99.34 seconds at 29.625 fps.

Important distinction: this yields a pixel-level *appearance timeline*. It is not the actual tablet/pen event stream and cannot recover pressure, tilt, pen-up telemetry or exact physical coordinates.

## 2. Writer-specific exemplar bank

`build_reference_glyph_bank.py` manually crops representative instances of `d`, `s`, `t`, `v`, digits, `=`, `−`, parentheses, `⇒` and superscript 2 from the teacher-added ink. There are 29 curated crops. Where the teacher wrote a character repeatedly (for example `t`, `2`, `3`, `=`, `−`), multiple samples are retained and selected cyclically for repeated use so the same bitmap is not stamped over and over.

Each `.npz` stores:

- `alpha`: the extracted ink mask for that crop;
- `reveal`: normalized first-seen timing derived from the original video frame index;
- `first_seen`: source frame indices for pixels;
- `source_fps`: frame rate used to obtain the timing map.

Characters absent from the reference formula are not fabricated from the crop bank. `x`, `y`, `+`, `5`, `9`, `u`, `n`, `i` and `z` use small hand-authored paths as an explicit fallback. This is the principal visual limitation in the demo.

## 3. MathInk intermediate representation

The LLM/planner should emit structured math nodes rather than strings. The current plan uses:

- `row` for horizontal composition;
- `symbol` and `operator` for characters/operations;
- `fence` for paired delimiters;
- `radical` for a root hook, radicand and vinculum;
- `superscript` and `subscript` for baseline-relative scripts;
- `fraction` for numerator, bar and denominator.

This ensures “under root of x2 minus x1 whole square” becomes a true radical with a bar, coordinate subscripts and raised powers. The renderer rejects raw `sqrt`/`^2` text in math nodes instead of silently printing them.

## 4. Pen order and animation

The renderer stores an ordered list of pen actions while traversing the MathInk tree. A radical is written in three gestures: draw its hook, write the radicand glyphs, then extend the vinculum. A fraction is written as numerator, fraction bar, denominator. For an extracted teacher glyph, the per-pixel `reveal` map preserves the order in which ink appeared in the source sample. For custom fallback glyphs, the path points define the stroke order and pen lifts.

The demo preview allocates the 15.45–24.30 second audio phrase to the full formula-writing action. It is rendered to a 1280×720, 24 fps video, then muxed with the matching original audio interval. It is intentionally a component demo, not the complete final video.

## 5. Source geometry

The actual PDF page is 960×540 points, i.e. 16:9. It was verified directly from `QuestionPPT.pptx.pdf`. The active background raster is rendered from that source at 1280×720. An earlier 4:3 assumption came from the UI preview frame and was incorrect; the new pipeline does not use that assumption.

## 6. Why not simply use a general handwriting font?

A font only supplies letter outlines. It does not understand that a fraction must have a numerator above a bar and a denominator below it, that a radical's vinculum must span its radicand, or that the teacher writes a derivation line by line with pauses and arrows. The required abstraction is math layout + pen trajectories + audio timing.

## 7. Future backend candidates

PEN-SIMULATOR is a promising candidate because it accepts LaTeX, uses MathJax for 2D math layout, supports handwriting data sources (including CROHME2023 and SCUT-IRAC COUCH), and exposes drawing callbacks. It is GPL-3.0 and requires a native build; it has not been installed/tested in this prototype. MathWriting provides useful online math-ink trajectories but is CC BY-NC-SA, so a commercial deployment needs rights clearance. The currently implemented writer-specific crop bank avoids silently depending on either external dataset.

## Acceptance criteria for the next full video

1. Every math expression is represented by MathInk nodes; no raw textual `sqrt`, `^2`, or `x2` fallback.
2. All coordinates use subscripts; powers use superscripts; radicals use hook + vinculum; fractions are stacked.
3. Writing order is explicit and varies between glyphs; repeated glyphs use multiple reference exemplars where available.
4. Custom fallback symbols are visually reviewed against the reference's stroke weight and slant.
5. Each annotation action is anchored to a transcript phrase and timed to the original audio.
6. The original question image remains unchanged at 16:9.
7. Full audio sample count is preserved when rendering the entire video.
8. The complete MP4 is reviewed visually at every transition before submission.
