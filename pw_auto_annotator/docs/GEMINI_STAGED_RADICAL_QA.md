# Staged radical fix QA

- Regression suite: **54 tests passed**.
- Parser: `d=sqrt{ }` and `d=sqrt_open` compile to a `radical_open` semantic node.
- Safety: `d=sqrt{}` remains rejected; empty fraction groups and empty parentheses remain rejected.
- Renderer: open radical hook and starter vinculum render before the radicand; append event adds the radicand and extends the bar.
- Integration: `write` open radical -> `append_radical` targeting the first event -> OCR-derived `circle` with an empty expression compiles and prepares successfully.
- Existing complete-radical rendering tests continue to pass.

No live Gemini request was made during this patch build. The user's saved raw response is the basis for the reproduced e1/e2/e5 test case.
