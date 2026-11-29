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
    """Render animated freehand paths with optional per-point pen pressure."""

    def __init__(self, size, paths, ink=(20, 20, 20, 238)):
        self.size = size
        self.ink = ink
        self.paths = []
        self.weights = []

        samples = 8

        for raw in paths:
            original = [
                (float(point[0]), float(point[1]))
                for point in raw["points"]
            ]
            if len(original) < 2:
                raise ValueError("A pen path requires at least two points")

            pressure = raw.get("pressure")
            if pressure is None:
                pressure = [1.0] * len(original)
            else:
                pressure = [float(value) for value in pressure]

            if len(pressure) != len(original):
                raise ValueError("Pen pressure must match the number of path points")

            smoothed = _smooth_points(original, samples=samples)

            # Smooth the pressure profile over the same subdivisions as the path.
            smooth_pressure = []
            subdivisions = samples if len(original) >= 3 else 1

            for i in range(len(original) - 1):
                for j in range(subdivisions):
                    u = j / subdivisions
                    eased = u * u * (3.0 - 2.0 * u)
                    value = pressure[i] + (pressure[i + 1] - pressure[i]) * eased
                    smooth_pressure.append(value)

            smooth_pressure.append(pressure[-1])

            if len(smooth_pressure) != len(smoothed):
                raise ValueError("Could not align smoothed path and pressure samples")

            lengths = [
                math.dist(smoothed[i], smoothed[i + 1])
                for i in range(len(smoothed) - 1)
            ]
            length = sum(lengths)

            prepared = {
                "points": smoothed,
                "pressure": smooth_pressure,
                "lengths": lengths,
                "length": length,
                "width": float(raw.get("width", 2.5)),
            }

            self.paths.append(prepared)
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

            points = path["points"]
            pressures = path["pressure"]
            lengths = path["lengths"]

            needed = path["length"] * local
            partial_points = [points[0]]
            partial_pressure = [pressures[0]]
            done = 0.0

            for i, segment_length in enumerate(lengths):
                if done + segment_length <= needed:
                    partial_points.append(points[i + 1])
                    partial_pressure.append(pressures[i + 1])
                    done += segment_length
                    continue

                fraction = max(
                    0.0,
                    min(1.0, (needed - done) / max(segment_length, 1e-9))
                )

                a, b = points[i], points[i + 1]
                x = a[0] + (b[0] - a[0]) * fraction
                y = a[1] + (b[1] - a[1]) * fraction

                p = (
                    pressures[i]
                    + (pressures[i + 1] - pressures[i]) * fraction
                )

                partial_points.append((x, y))
                partial_pressure.append(p)
                break

            # Draw the completed portion as connected, variable-width segments.
            for i in range(len(partial_points) - 1):
                a = partial_points[i]
                b = partial_points[i + 1]

                pressure_value = (
                    partial_pressure[i] + partial_pressure[i + 1]
                ) / 2.0

                stroke_width = max(
                    1, round(path["width"] * pressure_value)
                )
                radius = stroke_width / 2.0

                # Pillow expects ordinary Python coordinate tuples,
                # not NumPy arrays returned by _smooth_points().
                a_xy = (int(round(float(a[0]))), int(round(float(a[1]))))
                b_xy = (int(round(float(b[0]))), int(round(float(b[1]))))

                draw.line(
                    [a_xy, b_xy],
                    fill=self.ink,
                    width=int(stroke_width),
                    joint="curve",
                )

                # Round joins preserve continuity when pressure changes.
                for cx, cy in (a_xy, b_xy):
                    draw.ellipse(
                        (cx - int(radius), cy - int(radius),
                         cx + int(radius), cy + int(radius)),
                        fill=self.ink,
                    )

        return out


class HighlightOverlay:
    """Animated translucent marker stroke around an OCR-resolved text box."""

    def __init__(self, size, event):
        self.size = size
        self.x, self.y, self.width, self.height = map(
            float, event["bbox"]
        )

        color = event.get("color", "#FFE36E")
        rgb = tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))
        opacity = float(event.get("opacity", 0.32))

        self.fill = (*rgb, round(255 * opacity))

    def render(self, progress):
        progress = min(1.0, max(0.0, float(progress)))
        out = transparent(self.size)

        if progress <= 0 or self.width <= 0 or self.height <= 0:
            return out

        draw = ImageDraw.Draw(out)

        x_start = self.x
        x_end = self.x + self.width * progress

        center_y = self.y + self.height * 0.52
        half_height = self.height * 0.34

        cap_x = min(half_height, max(0.5, (x_end - x_start) / 2.0))
        cap_y = half_height

        if x_end - x_start <= 2.0 * cap_x:
            cx = (x_start + x_end) / 2.0
            draw.ellipse(
                (
                    cx - cap_x,
                    center_y - cap_y,
                    cx + cap_x,
                    center_y + cap_y,
                ),
                fill=self.fill,
            )
            return out

        left_body = x_start + cap_x
        right_body = x_end - cap_x

        samples = max(12, min(96, int((right_body - left_body) / 18)))
        upper = []
        lower = []

        for i in range(samples):
            u = i / (samples - 1)
            x = left_body + (right_body - left_body) * u

            # Subtle edge irregularity gives the marker a hand-drawn appearance.
            center_offset = (
                self.height * 0.018 * math.sin(2.0 * math.pi * u + 0.4)
            )
            thickness = half_height * (
                1.0 + 0.045 * math.sin(3.0 * math.pi * u + 0.7)
            )

            upper.append((x, center_y + center_offset - thickness))
            lower.append((x, center_y + center_offset + thickness))

        draw.polygon(upper + list(reversed(lower)), fill=self.fill)

        draw.ellipse(
            (
                x_start,
                center_y - cap_y,
                x_start + 2.0 * cap_x,
                center_y + cap_y,
            ),
            fill=self.fill,
        )

        draw.ellipse(
            (
                x_end - 2.0 * cap_x,
                center_y - cap_y,
                x_end,
                center_y + cap_y,
            ),
            fill=self.fill,
        )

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
        elif typ == "highlight":
            renderer = HighlightOverlay(canvas_size, event)
            item["highlight_renderer"] = renderer
            item["static"] = renderer.render(1.0)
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
                    overlay = item["renderer"].render_progress(
                        progress, transparent((width, height))
                    )
                elif "highlight_renderer" in item:
                    overlay = item["highlight_renderer"].render(progress)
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
