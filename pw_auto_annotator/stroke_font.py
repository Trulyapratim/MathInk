"""Small, deterministic single-line handwriting font for progressive pen animation.

The glyphs are vector centerline paths (not filled text outlines). The renderer
reveals each path in pen order and moves a pen tip along the active path.
"""
from __future__ import annotations
import math
from typing import Iterable

Point = tuple[float, float]
Stroke = list[Point]


def _ellipse(cx: float, cy: float, rx: float, ry: float,
             start: float = -90, end: float = 270, n: int = 16) -> Stroke:
    return [(cx + rx * math.cos(math.radians(start + (end-start)*i/(n-1))),
             cy + ry * math.sin(math.radians(start + (end-start)*i/(n-1))))
            for i in range(n)]


def _arc(cx: float, cy: float, rx: float, ry: float,
         start: float, end: float, n: int = 10) -> Stroke:
    return [(cx + rx * math.cos(math.radians(start + (end-start)*i/(n-1))),
             cy + ry * math.sin(math.radians(start + (end-start)*i/(n-1))))
            for i in range(n)]


# Glyph coordinate grid: x=0..7, normal body y=3..10, ascenders y=0,
# descenders extend to y=13. Each glyph is a list of ordered pen strokes.
G: dict[str, list[Stroke]] = {
    'a': [_ellipse(3.1, 6.7, 2.0, 3.0, -75, 285, 17), [(5.1, 7.5), (5.1, 3.5)]],
    'b': [[(1.0, 10), (1.0, 0)], [(1.0, 6.8), (2.6, 4.0), (4.8, 4.0), (5.7, 6.5), (5.0, 9.2), (2.7, 9.8), (1.0, 8.4)]],
    'c': [_arc(3.2, 6.8, 2.2, 3.0, 55, 305, 14)],
    'd': [_ellipse(3.0, 6.8, 2.0, 3.0, -75, 285, 17), [(5.0, 7.6), (5.0, 0.2)]],
    'e': [[(1.0, 6.5), (5.2, 6.2)], _arc(3.2, 6.7, 2.2, 3.0, -5, 285, 14)],
    'f': [[(4.8, 1.0), (3.7, 0.0), (2.2, 1.4), (2.2, 10.0)], [(0.7, 4.0), (4.8, 4.0)]],
    'g': [_ellipse(3.0, 6.4, 2.0, 2.8, -75, 285, 16), [(5.0, 6.8), (5.0, 11.4), (3.5, 13.0), (1.7, 12.4)]],
    'h': [[(1.0, 10), (1.0, 0)], [(1.0, 6.8), (2.7, 4.0), (4.5, 4.2), (5.5, 6.0), (5.5, 10)]],
    'i': [[(3.0, 4.0), (3.0, 10)], [(3.0, 1.1), (3.05, 1.15)]],
    'j': [[(4.0, 4.0), (4.0, 11.5), (2.8, 13.0), (1.0, 12.3)], [(4.0, 1.1), (4.05, 1.15)]],
    'k': [[(1.0, 10), (1.0, 0)], [(5.6, 4.0), (1.1, 7.2), (5.8, 10)]],
    'l': [[(2.8, 0), (2.8, 8.8), (3.4, 10), (4.5, 9.6)]],
    'm': [[(0.8, 10), (0.8, 4)], [(0.8, 6.8), (2.0, 4.0), (3.1, 4.4), (3.4, 6.0), (3.4, 10)], [(3.4, 6.8), (4.7, 4.0), (5.9, 4.5), (6.1, 6.0), (6.1, 10)]],
    'n': [[(1.0, 10), (1.0, 4)], [(1.0, 6.8), (2.7, 4.0), (4.5, 4.3), (5.5, 6.0), (5.5, 10)]],
    'o': [_ellipse(3.2, 6.8, 2.2, 3.0, -75, 285, 18)],
    'p': [[(1.0, 4.0), (1.0, 13)], [(1.0, 6.8), (2.6, 4.0), (4.8, 4.2), (5.6, 6.5), (4.9, 9.0), (2.7, 9.8), (1.0, 8.5)]],
    'q': [_ellipse(3.0, 6.7, 2.0, 2.9, -75, 285, 17), [(5.0, 6.5), (5.0, 13)]],
    'r': [[(1.0, 10), (1.0, 4)], [(1.0, 6.6), (2.6, 4.2), (4.8, 4.4)]],
    's': [[(5.3, 4.8), (4.1, 3.8), (2.0, 4.3), (1.4, 5.8), (4.7, 7.1), (5.2, 8.6), (3.7, 9.8), (1.5, 9.0)]],
    't': [[(3.0, 1.0), (3.0, 8.4), (4.0, 10.0), (5.0, 9.4)], [(0.8, 4.2), (5.0, 4.2)]],
    'u': [[(1.0, 4.0), (1.0, 7.9), (2.2, 10.0), (4.2, 9.6), (5.3, 7.5), (5.3, 4.0)]],
    'v': [[(0.8, 4.0), (3.1, 10), (5.7, 4.0)]],
    'w': [[(0.7, 4.0), (2.0, 10), (3.3, 6.5), (4.6, 10), (6.4, 4.0)]],
    'x': [[(1.0, 4.0), (5.5, 10)], [(5.5, 4.0), (1.0, 10)]],
    'y': [[(0.8, 4.0), (3.0, 9.8), (5.4, 4.0), (3.0, 11.5), (1.5, 13.0)]],
    'z': [[(1.0, 4.2), (5.4, 4.2), (1.0, 9.8), (5.5, 9.8)]],
    'D': [[(1.0, 0.0), (1.0, 10.5)], _arc(1.0, 5.2, 4.8, 5.2, -90, 90, 17)],
    '0': [_ellipse(3.2, 6.8, 2.2, 3.5, -75, 285, 18)],
    '1': [[(1.5, 2.5), (3.3, 0.5), (3.3, 10)], [(1.4, 10), (5.2, 10)]],
    '2': [[(1.0, 3.0), (2.2, 1.0), (4.6, 1.2), (5.5, 3.0), (4.8, 5.0), (1.0, 9.7), (5.7, 9.7)]],
    '3': [[(1.0, 1.7), (3.8, 0.8), (5.3, 2.5), (4.7, 4.7), (2.7, 5.4), (4.8, 5.8), (5.5, 8.0), (4.0, 10.0), (1.1, 9.3)]],
    '4': [[(4.8, 10), (4.8, 0.5), (0.8, 7.0), (5.8, 7.0)]],
    '5': [[(5.4, 1.0), (1.5, 1.0), (1.2, 5.0), (3.8, 4.4), (5.5, 6.1), (5.0, 8.8), (2.7, 10.0), (0.8, 9.0)]],
    '6': [[(5.0, 1.0), (3.0, 0.8), (1.0, 4.5), (1.2, 8.0), (3.0, 10.0), (5.2, 8.8), (5.5, 6.5), (3.5, 5.0), (1.2, 6.0)]],
    '7': [[(0.8, 1.0), (5.8, 1.0), (2.3, 10.0)]],
    '8': [_ellipse(3.2, 3.0, 1.9, 2.2, -90, 270, 12), _ellipse(3.2, 7.7, 2.2, 2.3, 90, 450, 13)],
    '9': [[(5.2, 5.5), (4.0, 1.0), (1.8, 1.0), (0.8, 3.2), (1.5, 5.5), (3.7, 6.0), (5.2, 4.4), (5.2, 1.0), (5.2, 10.0)]],
    ':': [[(2.0, 3.0), (2.05, 3.05)], [(2.0, 8.8), (2.05, 8.85)]],
    '.': [[(2.0, 9.7), (2.05, 9.75)]],
    ',': [[(2.0, 9.0), (1.5, 11.0)]],
    '-': [[(1.0, 6.5), (5.2, 6.5)]],
    '+': [[(3.1, 3.0), (3.1, 10)], [(0.5, 6.5), (5.7, 6.5)]],
    '=': [[(0.8, 5.0), (5.8, 5.0)], [(0.8, 8.2), (5.8, 8.2)]],
    '(': [[(4.8, 0.5), (2.5, 2.5), (1.5, 5.5), (2.5, 8.5), (4.8, 10.5)]],
    ')': [[(1.0, 0.5), (3.3, 2.5), (4.3, 5.5), (3.3, 8.5), (1.0, 10.5)]],
    '[': [[(4.4, 0.5), (1.5, 0.5), (1.5, 10.5), (4.4, 10.5)]],
    ']': [[(1.2, 0.5), (4.2, 0.5), (4.2, 10.5), (1.2, 10.5)]],
    '^': [[(1.0, 4.5), (3.0, 1.5), (5.0, 4.5)]],
    '/': [[(5.0, 0.0), (1.0, 11.0)]],
    ' ': [],
}

ADVANCE = {ch: 7.2 for ch in G}
ADVANCE[' '] = 4.3
ADVANCE[':'] = 4.2
ADVANCE['.'] = 3.5
ADVANCE[','] = 3.5
ADVANCE['('] = ADVANCE[')'] = 5.5
ADVANCE['['] = ADVANCE[']'] = 5.5


def _rotate_translate(path: Stroke, angle: float, dx: float, dy: float) -> Stroke:
    cx = sum(p[0] for p in path) / len(path)
    cy = sum(p[1] for p in path) / len(path)
    co, si = math.cos(angle), math.sin(angle)
    out = []
    for x, y in path:
        xx, yy = x-cx, y-cy
        out.append((cx + xx*co - yy*si + dx, cy + xx*si + yy*co + dy))
    return out


def build_glyph_strokes(text: str, x: float, y: float, font_size: float,
                        jitter: bool = True) -> list[Stroke]:
    """Return ordered pen-down paths in pixel coordinates."""
    scale = font_size / 12.0
    cursor = x
    result: list[Stroke] = []
    for index, ch in enumerate(text):
        if ch not in G:
            raise ValueError(f"Stroke font does not support character {ch!r}")
        paths = G[ch]
        # Tiny deterministic baseline/rotation variation prevents a rigid typeset look.
        angle = math.sin(index * 1.77 + 0.4) * 0.018 if jitter else 0.0
        dy = math.sin(index * 1.21 + 0.2) * scale * 0.12 if jitter else 0.0
        for path in paths:
            transformed = _rotate_translate(path, angle, 0.0, 0.0) if jitter and len(path)>1 else list(path)
            result.append([(cursor + px*scale, y + py*scale + dy) for px,py in transformed])
        cursor += ADVANCE[ch] * scale
    return result


def path_length(points: Stroke) -> float:
    return sum(math.dist(points[i], points[i+1]) for i in range(len(points)-1))


def path_prefix(points: Stroke, fraction: float) -> Stroke:
    if not points:
        return []
    if fraction >= 1:
        return list(points)
    if fraction <= 0:
        return [points[0]]
    target = path_length(points) * fraction
    out = [points[0]]
    for i in range(len(points)-1):
        a, b = points[i], points[i+1]
        seg = math.dist(a,b)
        if target >= seg:
            out.append(b)
            target -= seg
        else:
            q = target / max(seg, 1e-8)
            out.append((a[0] + (b[0]-a[0])*q, a[1] + (b[1]-a[1])*q))
            break
    return out


def make_stroke_schedule(text: str, x: float, y: float, font_size: float,
                         start: float, end: float, jitter: bool = True):
    """Assign pen-down paths and short pen-up pauses across an audio window."""
    glyphs = build_glyph_strokes(text, x, y, font_size, jitter=jitter)
    # Reconstruct the per-character sequence so spaces and pen lifts create pauses.
    scale = font_size / 12.0
    items = []
    cursor = x
    char_index = 0
    for ch in text:
        paths = G[ch]
        if ch == ' ':
            items.append({'kind':'pause', 'weight':0.085})
        else:
            for path in paths:
                transformed = _rotate_translate(path, math.sin(char_index*1.77+0.4)*0.018, 0, 0) if jitter and len(path)>1 else list(path)
                dy = math.sin(char_index*1.21+0.2)*scale*0.12 if jitter else 0.0
                pts = [(cursor + px*scale, y + py*scale + dy) for px,py in transformed]
                length = path_length(pts)
                if len(pts)==1:
                    length = 0.5
                items.append({'kind':'stroke','points':pts,'weight':max(length,0.5)})
                items.append({'kind':'pause','weight':0.035})
        cursor += ADVANCE[ch]*scale
        char_index += 1
        if ch != ' ':
            items.append({'kind':'pause','weight':0.018})

    total_pause = sum(i['weight'] for i in items if i['kind']=='pause')
    total_length = sum(i['weight'] for i in items if i['kind']=='stroke')
    duration = max(0.05, end-start)
    # Pauses are capped so fast narration does not make the pen appear to stop too often.
    pause_budget = min(total_pause, duration*0.17)
    draw_budget = max(0.01, duration-pause_budget)
    result=[]
    t=start
    for item in items:
        if item['kind']=='pause':
            dt = pause_budget * item['weight'] / max(total_pause,1e-8)
            result.append({'kind':'pause','start':t,'end':t+dt})
        else:
            dt = draw_budget * item['weight'] / max(total_length,1e-8)
            result.append({'kind':'stroke','points':item['points'],'start':t,'end':t+dt})
        t += dt
    # Pin the final action to the event end to avoid floating point drift.
    if result:
        result[-1]['end'] = end
    return result
