#!/usr/bin/env python3
"""Render the complete PW distance-solution lesson with MathInk.

This renderer preserves all completed pen marks, animates the current action,
and muxes the original narration from t=0. All timeline actions are data-driven
from plans/full_lesson_math_ink_plan.json.
"""
from __future__ import annotations
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw

from math_ink_engine import MathInkRenderer, ROOT, row_measure, _smooth_points


def transparent(size):
    return Image.new("RGBA", size, (0, 0, 0, 0))


def _find_radical(node, x, baseline, size):
    kind = node["type"]
    if kind == "radical":
        return x, baseline, size, node["radicand"]
    if kind == "radical_open":
        return x, baseline, size, None
    if kind == "row":
        cursor = x
        for child in node["children"]:
            found = _find_radical(child, cursor, baseline, size)
            if found:
                return found
            cursor += row_measure(child, size)[0] + size * 0.07
    elif kind == "fence":
        open_w = row_measure({"type": "symbol", "value": node["open"]}, size)[0]
        return _find_radical(node["body"], x + open_w + size * 0.04, baseline, size)
    elif kind in {"superscript", "subscript"}:
        base_w = row_measure(node["base"], size)[0]
        return _find_radical(node["base"], x, baseline, size)
    return None


class PathOverlay:
    def __init__(self, size, paths, ink=(20, 20, 20, 238)):
        self.size = size
        self.paths = paths
        self.ink = ink
        self.weights = []
        for p in paths:
            pts = _smooth_points(p["points"], samples=8)
            length = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
            self.weights.append(max(1.0, length))
        self.total = sum(self.weights) or 1.0

    def render(self, progress):
        progress = min(1.0, max(0.0, float(progress)))
        out = transparent(self.size)
        draw = ImageDraw.Draw(out)
        target = progress * self.total
        walked = 0.0
        for path, weight in zip(self.paths, self.weights):
            local = min(1.0, max(0.0, (target - walked) / weight))
            walked += weight
            if local <= 0:
                continue
            points = _smooth_points(path["points"], samples=8)
            lengths = [math.dist(points[i], points[i + 1]) for i in range(len(points) - 1)]
            needed = sum(lengths) * local
            partial = [points[0]]
            done = 0.0
            for i, seg_len in enumerate(lengths):
                if done + seg_len <= needed:
                    partial.append(points[i + 1])
                    done += seg_len
                    continue
                frac = (needed - done) / max(seg_len, 1e-9)
                a, b = points[i], points[i + 1]
                partial.append((a[0] + (b[0] - a[0]) * frac, a[1] + (b[1] - a[1]) * frac))
                break
            if len(partial) >= 2:
                xy = [(round(x), round(y)) for x, y in partial]
                width = max(2, round(path.get("width", 2.5)))
                draw.line(xy, fill=self.ink, width=width, joint="curve")
        return out


def prepare_events(plan, canvas_size):
    prepared = []
    by_id = {}
    for event in plan["events"]:
        typ = event["type"]
        item = {"event": event, "static": transparent(canvas_size)}
        if typ == "write_math":
            renderer = MathInkRenderer(canvas_size).layout(
                event["layout"], event["x"], event["baseline"], event["size"]
            )
            item["renderer"] = renderer
            item["static"] = renderer.render_static(transparent(canvas_size))
        elif typ == "append_radical_term":
            target_id = event["target_event_id"]
            base = by_id.get(target_id)
            if base is None:
                raise ValueError(f"append event {event['id']} references unavailable base {target_id}")
            be = base["event"]
            found = _find_radical(be["layout"], be["x"], be["baseline"], be["size"])
            if not found:
                raise ValueError(f"Base event {target_id} has no radical to extend")
            root_x, baseline, size, radicand = found
            rad_w = row_measure(radicand, size)[0] if radicand is not None else 0.0
            # For an open radical, e.g. d=sqrt{ }, begin immediately after
            # the already-written hook. For a completed radical, continue
            # after its existing radicand as before.
            old_bar_end = root_x + size * 0.72 + rad_w + size * (0.05 if radicand is not None else 0.0)
            append_x = old_bar_end + size * 0.10
            radicand_baseline = baseline - size * 0.04
            renderer = MathInkRenderer(canvas_size).layout(
                event["layout"], append_x, radicand_baseline, size
            )
            addition_width = row_measure(event["layout"], size)[0]
            new_bar_end = append_x + addition_width + size * 0.05
            bar_y = baseline - size * 0.98
            # Add the vinculum extension after the newly written term.
            renderer._custom_path(
                [(old_bar_end - size * 0.04, bar_y), (new_bar_end, bar_y + 0.4)],
                width=max(2.0, size * 0.045)
            )
            item["renderer"] = renderer
            item["static"] = renderer.render_static(transparent(canvas_size))
            item["computed"] = {
                "append_x": append_x, "old_bar_end": old_bar_end,
                "new_bar_end": new_bar_end, "bar_y": bar_y
            }
        elif typ == "paths":
            item["path_renderer"] = PathOverlay(canvas_size, event["paths"])
            item["static"] = item["path_renderer"].render(1.0)
        else:
            raise ValueError(f"Unsupported event type {typ!r} for {event['id']}")
        prepared.append(item)
        by_id[event["id"]] = item
    return prepared


def render_video(args):
    plan = json.loads(args.plan.read_text())
    bg = Image.open(args.background).convert("RGBA")
    width = int(plan["canvas"].get("width", 1280))
    height = int(plan["canvas"].get("height", 720))
    if abs(bg.width / bg.height - width / height) > 1e-4:
        raise ValueError("Background aspect ratio does not match plan canvas")
    bg = bg.resize((width, height), Image.Resampling.LANCZOS)
    prepared = prepare_events(plan, (width, height))

    duration = float(plan["audio"]["duration_seconds"])
    fps = int(args.fps)
    frame_count = round(duration * fps)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    silent_path = args.output.with_name(args.output.stem + "_silent.mp4")

    writer = cv2.VideoWriter(
        str(silent_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height)
    )
    if not writer.isOpened():
        raise RuntimeError("Could not initialise OpenCV video writer")

    # Precompute cumulative static boards. Without this, every frame would
    # composite every previously completed annotation again (O(frames*events)).
    # The event list is chronological and has nondecreasing end times.
    prefixes = [bg.copy()]
    for item in prepared:
        nxt = prefixes[-1].copy()
        nxt.alpha_composite(item["static"])
        prefixes.append(nxt)

    try:
        completed_count = 0
        for frame_index in range(frame_count):
            t = frame_index / fps
            while completed_count < len(prepared) and float(prepared[completed_count]["event"]["end"]) <= t:
                completed_count += 1
            frame = prefixes[completed_count].copy()
            # Usually one action is active; two overlap only at the final underline.
            for item in prepared[completed_count:]:
                event = item["event"]
                start, end = float(event["start"]), float(event["end"])
                if t < start:
                    break
                if t >= end:
                    frame.alpha_composite(item["static"])
                    continue
                progress = (t - start) / max(1e-9, end - start)
                if "renderer" in item:
                    overlay = item["renderer"].render_progress(progress, transparent((width, height)))
                else:
                    overlay = item["path_renderer"].render(progress)
                frame.alpha_composite(overlay)
            rgb = np.asarray(frame.convert("RGB"))
            writer.write(rgb[:, :, ::-1])
            if frame_index % (fps * 10) == 0:
                print(f"Rendered {t:5.1f}/{duration:.1f}s", flush=True)
    finally:
        writer.release()

    if args.silent:
        silent_path.replace(args.output)
        print(f"Saved silent video: {args.output}")
        return

    if not args.audio.exists():
        raise FileNotFoundError(args.audio)
    cmd = [
        "ffmpeg", "-y", "-v", "error", "-i", str(silent_path), "-i", str(args.audio),
        "-map", "0:v:0", "-map", "1:a:0", "-t", f"{duration:.6f}",
        "-c:v", "libx264", "-preset", args.preset, "-crf", str(args.crf),
        "-pix_fmt", "yuv420p", "-r", str(fps), "-fps_mode", "cfr",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", str(args.output)
    ]
    subprocess.run(cmd, check=True)
    silent_path.unlink(missing_ok=True)
    print(f"Saved full lesson: {args.output} ({frame_count} frames, {width}x{height}, {fps} fps)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True, help="Reviewed MathInk annotation plan JSON")
    parser.add_argument("--background", type=Path, required=True, help="Question/background image")
    parser.add_argument("--audio", type=Path, required=True, help="Original teacher narration (used without enhancement)")
    parser.add_argument("--output", type=Path, required=True, help="Destination MP4 path")
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--preset", default="fast")
    parser.add_argument("--crf", type=int, default=18)
    parser.add_argument("--silent", action="store_true")
    args = parser.parse_args()
    render_video(args)

if __name__ == "__main__":
    main()
