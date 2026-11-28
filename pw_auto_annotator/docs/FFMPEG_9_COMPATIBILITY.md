# FFmpeg 9 compatibility fix

The first run on Homebrew FFmpeg 9.1 failed only at the final mux stage with:

```text
Unrecognized option 'vsync'.
```

FFmpeg 9 removed the legacy `-vsync` option. The renderer now uses its modern per-output replacement:

```text
-r 24 -fps_mode cfr
```

This keeps the intended constant-frame-rate behavior. The annotation-plan generation, validation, 21 regression tests, and silent video render had already completed before the previous failure.

After updating, rerun `./run_final.sh` from `pw_auto_annotator`. It will regenerate the video, mux the source narration, and run the full decode check.
