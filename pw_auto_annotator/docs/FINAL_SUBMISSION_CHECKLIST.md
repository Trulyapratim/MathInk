# Final submission checklist — MathInk

**Status (28 November 2026):** Full-length candidate MP4 and source project are available. Human playback review and screen recording are still required.

## Deliverables

- [x] Full 70.8-second annotated MP4: `output/PW_MathInk_Final_Annotated_Video.mp4`.
- [x] Source code and reproducible run script: `run_final.sh`.
- [x] Full annotation plan: `plans/full_lesson_math_ink_plan.json`.
- [x] QA report: `docs/FINAL_QA_REPORT.md`.
- [x] Screen-recording instructions: `docs/DEMO_RECORDING_GUIDE.md`.
- [ ] Screen recording of actual tool execution.

## Automated QA

- [x] 11 timeline events validate.
- [x] 21/21 regression tests pass.
- [x] Full FFmpeg decode passes.
- [x] H.264 1280×720 at 24 fps.
- [x] AAC stereo 48 kHz audio, 70.805 seconds.
- [x] Video/audio stream duration difference is 13.3 ms, under one frame.
- [x] Decoded source/output audio cross-correlation around 39s reports 0.000s best offset (0.9999 correlation).
- [x] Correct result 5 units / option C is independently verified.
- [x] Sample frames reviewed at 12 timestamps.

## Final manual sign-off

- [ ] Watch all 70.8 seconds with sound, at normal speed.
- [ ] Confirm handwriting pacing and readability on a laptop display.
- [ ] Confirm all formulas appear at the matching spoken explanation.
- [ ] Confirm final answer and option C are not obscured.
- [ ] Capture genuine generation run using macOS screen recording (`Shift + Command + 5`).
- [ ] Re-open the final MP4 and ZIP from the actual submission folder.

## What not to submit

Do not submit the old full-length `font-reveal` / generic centerline renderer MP4s. The new full-length candidate is `output/PW_MathInk_Final_Annotated_Video.mp4`.
