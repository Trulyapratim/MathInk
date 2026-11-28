#!/usr/bin/env python3
"""Extract the teacher-added ink layer and per-pixel first-appearance timing.

This is a reference-analysis utility, not a handwriting model by itself. It
turns the supplied sample recording into source material for a writer-specific
stroke bank. It assumes the camera/slide is fixed and the selected clean frame
contains no teacher annotations.
"""
from __future__ import annotations
import argparse, json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video", type=Path)
    ap.add_argument("--clean-time", type=float, default=0.0)
    ap.add_argument("--threshold", type=int, default=26)
    ap.add_argument("--confirm-frames", type=int, default=2)
    ap.add_argument("--stride", type=int, default=3, help="Process every Nth source frame (default 3 ~= 10 fps)")
    ap.add_argument("--scale", type=float, default=0.5, help="Downscale factor for analysis")
    ap.add_argument("--roi", type=str, default="200,330,1950,1210", help="Analysis crop x1,y1,x2,y2 in source pixels")
    ap.add_argument("--out-dir", type=Path, default=Path("reference_ink"))
    args = ap.parse_args()
    if not args.video.exists():
        raise SystemExit(f"Reference video not found: {args.video}")
    if args.confirm_frames < 1:
        raise SystemExit("--confirm-frames must be >= 1")

    cap = cv2.VideoCapture(str(args.video))
    if not cap.isOpened():
        raise SystemExit(f"Cannot open reference video: {args.video}")
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    duration = count / fps if fps > 0 else 0.0
    if not (0 <= args.clean_time < duration):
        raise SystemExit("clean-time must be within the video")

    cap.set(cv2.CAP_PROP_POS_MSEC, args.clean_time * 1000)
    ok, clean = cap.read()
    if not ok:
        raise SystemExit("Could not read clean reference frame")
    roi = tuple(int(v) for v in args.roi.split(","))
    if len(roi) != 4 or roi[2] <= roi[0] or roi[3] <= roi[1]:
        raise SystemExit("roi must be x1,y1,x2,y2")
    x1,y1,x2,y2=roi
    clean = cv2.resize(clean[y1:y2, x1:x2], None, fx=args.scale, fy=args.scale, interpolation=cv2.INTER_AREA)
    base = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY).astype(np.int16)

    # first_seen stores the source frame index. 0xffff means no confirmed ink.
    rh,rw=base.shape
    first_seen = np.full((rh, rw), 65535, dtype=np.uint16)
    consecutive = np.zeros((rh, rw), dtype=np.uint8)
    cap.set(cv2.CAP_PROP_POS_MSEC, (args.clean_time + 0.05) * 1000)
    idx = int(round((args.clean_time + 0.05) * fps))
    last_gray = None
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if idx % args.stride != 0:
            idx += 1
            continue
        frame = cv2.resize(frame[y1:y2, x1:x2], (rw, rh), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.int16)
        # Teacher ink is darker than the clean slide. This avoids treating
        # harmless codec noise in white areas as a pen stroke.
        darkness_delta = base - gray
        candidate = darkness_delta >= args.threshold
        consecutive = np.where(candidate, np.minimum(consecutive + 1, 255), 0).astype(np.uint8)
        newly_confirmed = (first_seen == 65535) & (consecutive >= args.confirm_frames)
        first_seen[newly_confirmed] = idx
        last_gray = gray
        idx += 1
    cap.release()
    if last_gray is None:
        raise SystemExit("No frames were processed after the clean frame")

    final_delta = np.maximum(base - last_gray, 0)
    final_mask = (final_delta >= args.threshold).astype(np.uint8) * 255
    # Keep only pixels that are both present in the final annotation layer and
    # were seen during the recording; exclude unconfirmed single-frame noise.
    final_mask[first_seen == 65535] = 0
    alpha = np.clip((final_delta - args.threshold) * 3.0, 0, 255).astype(np.uint8)
    alpha[final_mask == 0] = 0
    rgba = np.zeros((rh, rw, 4), dtype=np.uint8)
    rgba[:, :, :3] = (14, 14, 14)
    rgba[:, :, 3] = alpha

    args.out_dir.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, "RGBA").save(args.out_dir / "teacher_ink_layer.png")
    Image.fromarray(final_mask, "L").save(args.out_dir / "teacher_ink_mask.png")
    np.savez_compressed(args.out_dir / "teacher_ink_timing.npz", first_seen=first_seen, fps=np.float32(fps), clean_time=np.float32(args.clean_time))
    valid = first_seen != 65535
    first_sec = float(first_seen[valid].min() / fps) if valid.any() else None
    last_sec = float(first_seen[valid].max() / fps) if valid.any() else None
    profile = {
        "source": args.video.name,
        "width": width,
        "height": height,
        "analysis_width": rw,
        "analysis_height": rh,
        "fps": fps,
        "frame_count": count,
        "duration_seconds": duration,
        "clean_frame_seconds": args.clean_time,
        "darkness_threshold": args.threshold,
        "confirm_frames": args.confirm_frames,
        "stride_source_frames": args.stride,
        "analysis_scale": args.scale,
        "source_roi_xyxy": list(roi),
        "confirmed_ink_pixels": int(valid.sum()),
        "first_confirmed_ink_seconds": first_sec,
        "last_confirmed_ink_seconds": last_sec,
        "assumption": "Fixed camera and a clean reference frame; output is a style-analysis layer, not a general background-removal solution."
    }
    (args.out_dir / "profile.json").write_text(json.dumps(profile, indent=2) + "\n")
    print(json.dumps(profile, indent=2))

if __name__ == "__main__":
    main()
