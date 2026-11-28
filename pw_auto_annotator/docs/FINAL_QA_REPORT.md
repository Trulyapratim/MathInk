# Final MathInk render — QA report

**Artifact:** `output/PW_MathInk_Final_Annotated_Video.mp4`  
**Render date:** 28 November 2026  
**Status:** Candidate full-length submission; full human playback and screen recording remain final handoff tasks.

## Automated checks

- Full semantic timeline: 11 events, valid.
- Regression suite: 21/21 tests passed.
- Full FFmpeg decode: passed with no decode errors.
- Video: H.264, 1280×720, 24 fps, 70.791667-second video stream.
- Audio: AAC, stereo, 48 kHz, 70.805-second audio stream.
- Container duration: 70.805 seconds.
- Video/audio stream duration difference: 13.3 ms (less than one 24-fps frame).
- Original-to-output decoded-audio cross-correlation around 39 seconds: best offset 0.000 seconds; correlation 0.9999. The output audio was AAC-encoded, so bit-for-bit identity is not claimed.
- Question slide geometry: 16:9 preserved.
- Mathematical result independently verified: distance = 5 units; correct option C.

## Visual review points

The contact sheet `output/full_review/contact_sheet_final.jpg` samples the video at 5, 18, 22, 27, 34, 42, 49, 55, 59, 64, 68 and 70 seconds.

Key stages checked:

- 5s: given coordinate pairs are underlined.
- 18–22s: general formula writing is in progress.
- 27–34s: 3D z-term is appended and its radical bar extended.
- 42–49s: y-coordinate substitution is appended as a separate action.
- 55–59s: numerical simplification steps are written.
- 64–70s: final `d = 5` is underlined and option C is circled.

## Remaining manual checks

1. Watch the entire video with sound once, preferably in QuickTime/VLC on the target device.
2. Confirm the visual rhythm feels natural at normal playback speed, especially 24–48 seconds.
3. Record the tool running end-to-end for the assignment's process-demonstration requirement.
4. Keep a copy of the final MP4 and the source ZIP before any final edits.
