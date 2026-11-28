# M2 test report

Date: 2026-11-28

## Automated tests

The complete local test suite passes **44/46 tests** after the Gemini schema-flattening fix.

M2-specific tests cover:

- Flat Gemini response schema has no recursive `$ref`, `$defs` or `anyOf` structures.
- MathInk expression parser converts radicals, fractions, superscripts, subscripts and grouped expressions into semantic nodes.
- Unsupported notation is rejected instead of silently becoming visible text.
- Flat event DTOs compile into the renderer's semantic plan format.
- OCR text targets produce deterministic underline/circle path geometry.
- A gesture target missing from OCR is rejected.
- Radical continuation points to a previously written radical event.
- Schema-complexity errors retry once in JSON mode without a response schema.
- Local semantic validation still checks glyph support, source phrases, times, event references and geometry.
- Draft plans remain marked `needs_teacher_review`.

The existing M0/M1 tests continue to pass, covering image/audio preflight, duration and aspect ratio checks, math layout, radical drawing, pen-stroke reveal and the supplied full-lesson timeline.

## Manual checks in the build environment

- Tesseract OCR successfully extracted 24 tokens from the supplied 1280x720 question image.
- `validate_math_ink_plan.py` accepts the supplied 11-event plan after glyph/layout checks.
- The flat provider schema serializes to 669 bytes and contains no recursive references.
- The math expression parser successfully measures `d=sqrt{(x_2-x_1)^2+(y_2-y_1)^2}` using the existing MathInk glyph bank.

## Not yet verified

- No successful live Gemini API request was completed in this build environment. The user's first live request exposed the old recursive-schema flattening failure. This patch removes that recursive provider schema and adds a JSON-mode retry for the same error. The user must rerun the request on their Mac with their own key.
- Model-generated plans need evaluation on unseen lessons and mandatory teacher review. Passing JSON schema and local validators is not proof of mathematical correctness.
