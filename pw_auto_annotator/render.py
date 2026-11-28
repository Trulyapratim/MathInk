#!/usr/bin/env python3
"""Render a timed annotation plan over a static question image and mux the narration.

Coordinates are normalized to the background canvas (0..1), so plans survive
resolution changes. Rendering is deterministic: the plan is the single source
of truth for every visual event.
"""
from __future__ import annotations
import argparse, json, math, subprocess, sys
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
from stroke_font import make_stroke_schedule, path_prefix

def rgba(hex_color: str, alpha: int = 255):
    value = hex_color.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return tuple(int(value[i:i+2], 16) for i in (0, 2, 4)) + (alpha,)


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def progress(now: float, start: float, end: float) -> float:
    if now < start:
        return 0.0
    if end <= start:
        return 1.0
    return clamp((now - start) / (end - start))


def normalized_box(box, w, h):
    x, y, bw, bh = box
    return (int(x*w), int(y*h), int((x+bw)*w), int((y+bh)*h))


def draw_handwritten_text(layer: Image.Image, event: dict[str, Any], now: float,
                          scale: float):
    """Animate real vector pen-down paths, with a moving pen tip.

    Unlike a glyph crop/reveal, each character is constructed from centerline
    strokes and drawn in stroke order. The pen tip is visible only while ink is
    being laid down; pauses represent pen lifts between strokes.
    """
    schedule = event.get("_stroke_schedule", [])
    if not schedule:
        return
    draw = ImageDraw.Draw(layer, "RGBA")
    color = rgba(event.get("color", "#202020"))
    width = max(2, int((event.get("stroke_width") or 3.0) * scale))
    tip_radius = max(2, int(2.4 * scale))
    active_tip = None
    for item in schedule:
        if item["kind"] == "pause":
            if now < item["start"]:
                break
            continue
        if now < item["start"]:
            break
        pts = item["points"]
        if now >= item["end"]:
            visible = pts
        else:
            span = max(1e-6, item["end"] - item["start"])
            fraction = clamp((now - item["start"]) / span)
            visible = path_prefix(pts, fraction)
            if visible:
                active_tip = visible[-1]
            if len(visible) >= 2:
                draw.line(visible, fill=color, width=width, joint="curve")
                r = max(1, width // 2)
                draw.ellipse((visible[0][0]-r, visible[0][1]-r,
                              visible[0][0]+r, visible[0][1]+r), fill=color)
            break
        if len(visible) >= 2:
            draw.line(visible, fill=color, width=width, joint="curve")
            r = max(1, width // 2)
            draw.ellipse((visible[0][0]-r, visible[0][1]-r,
                          visible[0][0]+r, visible[0][1]+r), fill=color)
            draw.ellipse((visible[-1][0]-r, visible[-1][1]-r,
                          visible[-1][0]+r, visible[-1][1]+r), fill=color)
        elif len(visible) == 1:
            x, y = visible[0]
            draw.ellipse((x-width, y-width, x+width, y+width), fill=color)
    if active_tip is not None:
        x, y = active_tip
        draw.ellipse((x-tip_radius, y-tip_radius, x+tip_radius, y+tip_radius), fill=color)
        # A tiny white glint makes the cursor read as a moving pen nib.
        inner = max(1, tip_radius // 3)
        draw.ellipse((x-inner, y-inner, x+inner, y+inner), fill=(255,255,255,220))

def draw_progress_line(draw, p, x1, y1, x2, y2, fill, width):
    if p <= 0:
        return
    ex = x1 + (x2-x1)*p
    ey = y1 + (y2-y1)*p
    draw.line((x1, y1, ex, ey), fill=fill, width=width)


def draw_event(layer: Image.Image, event: dict[str, Any], now: float,
               scale: float):
    w, h = layer.size
    p = progress(now, float(event.get("start", 0)), float(event.get("end", 0)))
    if p <= 0:
        return
    draw = ImageDraw.Draw(layer, "RGBA")
    typ = event.get("type")
    color = rgba(event.get("color", "#202020"))
    width = max(2, int((event.get("width") or 3) * scale))

    if typ == "write":
        draw_handwritten_text(layer, event, now, scale)
    elif typ == "highlight":
        x1, y1, x2, y2 = normalized_box(event["bbox"], w, h)
        x2p = int(x1 + (x2-x1)*p)
        fill = rgba(event.get("color", "#FFE36E"), int(255*float(event.get("opacity") if event.get("opacity") is not None else 0.28)))
        draw.rounded_rectangle((x1, y1, max(x1+1, x2p), y2), radius=max(4, int(10*scale)), fill=fill)
    elif typ == "box":
        x1, y1, x2, y2 = normalized_box(event["bbox"], w, h)
        # Trace a rectangle perimeter in four stages.
        pts = [(x1,y1),(x2,y1),(x2,y2),(x1,y2),(x1,y1)]
        lengths = [math.dist(pts[i], pts[i+1]) for i in range(4)]
        remaining = sum(lengths)*p
        path = [pts[0]]
        for i, seglen in enumerate(lengths):
            if remaining <= 0:
                break
            take = min(seglen, remaining)
            a, b = pts[i], pts[i+1]
            q = take / max(seglen, 1)
            path.append((int(a[0]+(b[0]-a[0])*q), int(a[1]+(b[1]-a[1])*q)))
            remaining -= take
        if len(path) > 1:
            draw.line(path, fill=color, width=width, joint="curve")
    elif typ in ("underline", "arrow"):
        x1, y1 = int(event["x1"]*w), int(event["y1"]*h)
        x2, y2 = int(event["x2"]*w), int(event["y2"]*h)
        draw_progress_line(draw, p, x1, y1, x2, y2, color, width)
        if typ == "arrow" and p >= 0.85:
            angle = math.atan2(y2-y1, x2-x1)
            head = max(10, int(17*scale))
            a1 = angle + math.radians(150)
            a2 = angle - math.radians(150)
            draw.line((x2,y2,x2+head*math.cos(a1),y2+head*math.sin(a1)), fill=color, width=width)
            draw.line((x2,y2,x2+head*math.cos(a2),y2+head*math.sin(a2)), fill=color, width=width)
    elif typ == "circle":
        x1, y1, x2, y2 = normalized_box(event["bbox"], w, h)
        # Arc trace from top-left around the ellipse.
        draw.arc((x1,y1,x2,y2), start=270, end=270+360*p, fill=color, width=width)
    else:
        raise ValueError(f"Unsupported annotation type: {typ}")


def validate_plan(plan: dict, duration: float):
    errors = []
    events = plan.get("events")
    if not isinstance(events, list) or not events:
        errors.append("plan.events must be a non-empty list")
        return errors
    allowed = {"write", "highlight", "box", "underline", "arrow", "circle"}
    seen = set()
    for i, ev in enumerate(events):
        tag = ev.get("id", f"event[{i}]")
        if tag in seen:
            errors.append(f"{tag}: duplicate event id")
        seen.add(tag)
        if ev.get("type") not in allowed:
            errors.append(f"{tag}: unsupported type {ev.get('type')}")
        start, end = ev.get("start"), ev.get("end")
        if not isinstance(start, (int,float)) or not isinstance(end, (int,float)):
            errors.append(f"{tag}: start/end must be numbers")
        elif start < 0 or end <= start or end > duration + 0.25:
            errors.append(f"{tag}: invalid timing {start}..{end} for duration {duration:.3f}s")
        if ev.get("type") in {"write"} and not ev.get("text"):
            errors.append(f"{tag}: write event needs text")
        if ev.get("type") in {"highlight", "box", "circle"}:
            b = ev.get("bbox", [])
            if len(b) != 4 or any(not isinstance(v,(int,float)) for v in b):
                errors.append(f"{tag}: bbox must be [x,y,width,height]")
            elif any(v < 0 or v > 1 for v in b) or b[0]+b[2] > 1 or b[1]+b[3] > 1:
                errors.append(f"{tag}: bbox must lie inside normalized canvas")
        if ev.get("type") in {"underline", "arrow"}:
            for k in ("x1","y1","x2","y2"):
                if not isinstance(ev.get(k), (int,float)) or not 0 <= ev[k] <= 1:
                    errors.append(f"{tag}: {k} must be between 0 and 1")
        if ev.get("type") == "write":
            for k in ("x","y"):
                if not isinstance(ev.get(k),(int,float)) or not 0 <= ev[k] <= 1:
                    errors.append(f"{tag}: {k} must be between 0 and 1")
    return errors


def probe_duration(audio_path: Path) -> float:
    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path)]
    out = subprocess.check_output(cmd, text=True).strip()
    return float(out)


def render(background_path: Path, audio_path: Path, plan_path: Path, output_path: Path,
           width: int = 1280, fps: int = 24):
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    normalized_audio = output_path.with_name(output_path.stem + ".audio_normalized.wav")
    normalize_cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(audio_path),
        "-vn", "-af", "asetpts=PTS-STARTPTS", "-ar", "48000", "-ac", "2",
        "-c:a", "pcm_s16le", str(normalized_audio)
    ]
    normalized = subprocess.run(normalize_cmd, capture_output=True, text=True)
    if normalized.returncode != 0:
        raise RuntimeError(f"Audio normalization failed ({normalized.returncode}): {normalized.stderr}")
    duration = probe_duration(normalized_audio)
    errors = validate_plan(plan, duration)
    if errors:
        raise ValueError("Invalid plan:\n- " + "\n- ".join(errors))

    bg = Image.open(background_path).convert("RGB")
    height = int(round(bg.height * width / bg.width))
    height += height % 2
    bg = bg.resize((width, height), Image.Resampling.LANCZOS)
    scale = width / float(plan.get("canvas", {}).get("width", 1280))
    # The last CFR frame must not extend more than one frame beyond the
    # decoded narration. Flooring keeps the final A/V duration difference <1/FPS.
    nframes = max(1, int(math.floor(duration * fps)))
    base_frame = bg.convert("RGBA")
    if output_path.exists():
        output_path.unlink()

    # Prepare vector writing paths once. Rendering 1,700 frames should not
    # repeatedly tokenize or lay out text, which also keeps the process stable.
    prepared_events = []
    for original in plan["events"]:
        event = dict(original)
        if event.get("type") == "write":
            event["_stroke_schedule"] = make_stroke_schedule(
                str(event.get("text", "")),
                float(event.get("x", 0.1))*width,
                float(event.get("y", 0.5))*height,
                float(event.get("font_size", 36))*scale,
                float(event["start"]), float(event["end"]),
                jitter=True,
            )
        prepared_events.append(event)

    # Two-pass export: encode a CFR video-only stream first, then mux narration
    # in a separate FFmpeg invocation. This avoids any coupling between Python's
    # frame-generation speed and audio packet scheduling.
    video_only = output_path.with_name(output_path.stem + ".video_only.mp4")
    if video_only.exists():
        video_only.unlink()
    raw_cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-video_size", f"{width}x{height}",
        "-framerate", str(fps), "-i", "pipe:0", "-an",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-r", str(fps), "-fps_mode", "cfr", "-video_track_timescale", str(fps*1000),
        "-movflags", "+faststart", str(video_only)
    ]
    proc = subprocess.Popen(raw_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for frame_idx in range(nframes):
            t = frame_idx / fps
            frame = base_frame.copy()
            overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            for event in prepared_events:
                draw_event(overlay, event, t, scale)
            frame.alpha_composite(overlay)
            proc.stdin.write(np.asarray(frame.convert("RGB"), dtype=np.uint8).tobytes())
            if frame_idx % (fps * 10) == 0:
                print(f"Rendered {t:6.1f}s / {duration:5.1f}s", file=sys.stderr)
        proc.stdin.close()
        stderr = proc.stderr.read().decode("utf-8", errors="replace")
        code = proc.wait()
        if code != 0:
            raise RuntimeError(f"FFmpeg video encode failed ({code}): {stderr}")
    except Exception:
        if proc.poll() is None:
            proc.kill()
        raise

    mux_cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(video_only), "-i", str(normalized_audio),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-t", f"{duration:.6f}",
        "-movflags", "+faststart", str(output_path)
    ]
    mux = subprocess.run(mux_cmd, capture_output=True, text=True)
    if mux.returncode != 0:
        raise RuntimeError(f"FFmpeg audio mux failed ({mux.returncode}): {mux.stderr}")
    video_only.unlink(missing_ok=True)
    normalized_audio.unlink(missing_ok=True)
    print(f"Saved {output_path} ({duration:.3f}s decoded narration, {width}x{height}, {fps}fps; CFR video then separate audio mux)")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--audio", required=True, type=Path)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--fps", type=int, default=24)
    args = parser.parse_args()
    render(args.image, args.audio, args.plan, args.output, args.width, args.fps)

if __name__ == "__main__":
    main()
