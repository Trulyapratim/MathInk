AUTHORITATIVE FINAL OUTPUT
==========================

PW_MathInk_Final_Annotated_Video.mp4 is the one full-length final annotated lesson video.

The formula-segment demo is not included as an MP4 in this clean package; its still-frame/contact-sheet previews are retained for inspection.

The standalone final video is byte-for-byte identical to this file in the supplied clean package. Verify with:

  shasum -a 256 PW_MathInk_Final_Annotated_Video.mp4

Video: H.264, 1280x720, 24 fps
Audio: AAC, 48 kHz, stereo
Duration: approximately 70.805 seconds


GRADIO END-TO-END QA RENDER
===========================

The Gradio recovery workflow also produced a separate session MP4 under
work/gradio_sessions/<session-id>/output/final_annotated_lesson.mp4.

This is a five-event application test render (four mathematical writing
events and one path event), at 4000x2250, 24 fps, approximately 70.805 seconds.
Its plan contains no highlight event, so no highlight is expected in this render.
The associated quality report records uncovered narration spans and retains
the teacher-review warning.

This session render is QA evidence, not a replacement for the authoritative
submission video named above. The existing annotation JSON was intentionally
preserved for the submission freeze.
