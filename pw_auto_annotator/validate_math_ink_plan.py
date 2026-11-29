#!/usr/bin/env python3
"""Validate a semantic MathInk plan before rendering.

This intentionally rejects plain-text sqrt / caret notation so a math renderer
cannot silently fall back to a typographic string.
"""
import json, math, sys
from pathlib import Path
from math_ink_engine import glyph, row_measure

ALLOWED = {"row", "symbol", "operator", "fence", "fraction", "radical", "radical_open", "superscript", "subscript", "text", "placeholder"}

def walk(node, errors, path="root"):
    if not isinstance(node, dict):
        errors.append(f"{path}: node must be an object")
        return
    kind = node.get("type")
    if kind not in ALLOWED:
        errors.append(f"{path}: unsupported node type {kind!r}")
        return
    if kind == "row":
        children=node.get("children")
        if not isinstance(children,list) or not children:
            errors.append(f"{path}: row must have non-empty children")
        else:
            for i,ch in enumerate(children): walk(ch, errors, f"{path}.children[{i}]")
    elif kind in {"superscript", "subscript"}:
        if "base" not in node or "script" not in node:
            errors.append(f"{path}: {kind} requires base and script")
        else:
            walk(node["base"],errors,path+".base"); walk(node["script"],errors,path+".script")
    elif kind == "radical":
        if "radicand" not in node:
            errors.append(f"{path}: radical requires radicand")
        else: walk(node["radicand"],errors,path+".radicand")
    elif kind == "radical_open":
        # Deliberate in-progress pen state; a later append event supplies the radicand.
        if set(node) != {"type"}:
            errors.append(f"{path}: radical_open must not contain a radicand")
    elif kind == "fraction":
        for k in ("numerator","denominator"):
            if k not in node: errors.append(f"{path}: fraction missing {k}")
            else: walk(node[k],errors,path+"."+k)
    elif kind == "fence":
        if not all(k in node for k in ("open","body","close")):
            errors.append(f"{path}: fence requires open/body/close")
        else: walk(node["body"],errors,path+".body")
    elif kind in {"symbol","operator","text"}:
        value=node.get("value")
        if not isinstance(value,str) or not value:
            errors.append(f"{path}: {kind} requires non-empty value")
        if kind == "text" and value and any(t in value.lower() for t in ("sqrt", "^2", "^3")):
            errors.append(f"{path}: text node contains raw math notation; use radical/superscript nodes")
        if isinstance(value, str):
            for char in value:
                if char == " ":
                    continue
                normalized = "-" if char in ("−", "–") else char
                try:
                    glyph(normalized)
                except Exception:
                    errors.append(f"{path}: unsupported MathInk glyph {char!r}")
    elif kind == "placeholder":
        if not node.get("ref"):
            errors.append(f"{path}: placeholder requires ref")

def main():
    p=Path(sys.argv[1] if len(sys.argv)>1 else "plans/math_ink_plan.json")
    data=json.loads(p.read_text())
    errors=[]
    events=data.get("events",[])
    if not events: errors.append("plan: no events")
    duration=float(data.get("audio",{}).get("duration_seconds",0))
    seen=set()
    for i,e in enumerate(events):
        eid=e.get("id",f"events[{i}]")
        if eid in seen: errors.append(f"events[{i}]: duplicate id {eid!r}")
        seen.add(eid)
        start,end=e.get("start"),e.get("end")
        if not isinstance(start,(int,float)) or not isinstance(end,(int,float)) or end<=start:
            errors.append(f"events[{i}]: invalid time window")
        elif duration and (start < 0 or end > duration + 0.05):
            errors.append(f"events[{i}]: time window exceeds audio duration")
        typ=e.get("type")
        if typ in {"write_math", "append_radical_term", "extend_radical"}:
            node=e.get("layout",e.get("append_to_radicand",{}))
            walk(node,errors,f"events[{i}].layout")
            if typ == "write_math":
                try:
                    measured = row_measure(node, float(e.get("size", 39)))[0]
                    x = float(e.get("x", 0)); baseline = float(e.get("baseline", 0)); size = float(e.get("size", 39))
                    if x < 0 or x + measured > int(data.get("canvas", {}).get("width", 1280)):
                        errors.append(f"events[{i}]: writing layout exceeds canvas width")
                    if baseline - size * 1.3 < 0 or baseline + size * 0.35 > int(data.get("canvas", {}).get("height", 720)):
                        errors.append(f"events[{i}]: writing layout exceeds canvas height")
                except Exception as exc:
                    errors.append(f"events[{i}]: cannot measure MathInk layout: {exc}")
            if typ in {"append_radical_term", "extend_radical"}:
                target=e.get("target_event_id")
                prior=[x for x in events[:i] if x.get("id")==target]
                if not prior:
                    errors.append(f"events[{i}]: radical append target {target!r} must precede it")
        elif typ == "highlight":
            bbox = e.get("bbox")
            if not isinstance(bbox, list) or len(bbox) != 4:
                errors.append(
                    f"events[{i}]: highlight requires bbox [x, y, width, height]"
                )
            else:
                try:
                    bx, by, bw, bh = [float(value) for value in bbox]
                    if not all(math.isfinite(value) for value in (bx, by, bw, bh)):
                        errors.append(f"events[{i}]: highlight bbox values must be finite")
                    elif (
                        bx < 0 or by < 0 or bw <= 0 or bh <= 0
                        or bx + bw > int(data.get("canvas", {}).get("width", 1280))
                        or by + bh > int(data.get("canvas", {}).get("height", 720))
                    ):
                        errors.append(f"events[{i}]: highlight bbox exceeds canvas bounds")
                except (TypeError, ValueError):
                    errors.append(f"events[{i}]: highlight bbox must contain numbers")

            opacity = e.get("opacity", 0.32)
            if (
                isinstance(opacity, bool)
                or not isinstance(opacity, (int, float))
                or not math.isfinite(float(opacity))
                or not 0.05 <= float(opacity) <= 0.65
            ):
                errors.append(
                    f"events[{i}]: highlight opacity must be between 0.05 and 0.65"
                )

            if not isinstance(e.get("target_text"), str) or not e["target_text"].strip():
                errors.append(f"events[{i}]: highlight requires target_text")

        elif typ == "paths":
            paths=e.get("paths")
            if not isinstance(paths,list) or not paths:
                errors.append(f"events[{i}]: paths event requires at least one path")
            else:
                width=int(data.get("canvas",{}).get("width",1280))
                height=int(data.get("canvas",{}).get("height",720))
                for j,path in enumerate(paths):
                    pts=path.get("points",[])
                    if len(pts)<2: errors.append(f"events[{i}].paths[{j}]: needs at least two points")
                    stroke_width = path.get("width", 3.0)
                    if (
                        isinstance(stroke_width, bool)
                        or not isinstance(stroke_width, (int, float))
                        or not math.isfinite(float(stroke_width))
                        or float(stroke_width) <= 0
                    ):
                        errors.append(f"events[{i}].paths[{j}]: invalid stroke width")

                    pressure = path.get("pressure")
                    if pressure is not None:
                        if not isinstance(pressure, list) or len(pressure) != len(pts):
                            errors.append(
                                f"events[{i}].paths[{j}]: pressure must match point count"
                            )
                        else:
                            for k, value in enumerate(pressure):
                                if (
                                    isinstance(value, bool)
                                    or not isinstance(value, (int, float))
                                    or not math.isfinite(float(value))
                                    or not 0.4 <= float(value) <= 1.5
                                ):
                                    errors.append(
                                        f"events[{i}].paths[{j}].pressure[{k}]: invalid pressure"
                                    )
                    for k,pt in enumerate(pts):
                        if len(pt)!=2 or not (0<=pt[0]<width and 0<=pt[1]<height):
                            errors.append(f"events[{i}].paths[{j}].points[{k}]: out of canvas bounds")
        else:
            errors.append(f"events[{i}]: unsupported event type {typ!r}")
    if errors:
        print("INVALID")
        print("\n".join("- "+x for x in errors))
        sys.exit(1)
    print(f"VALID: {len(events)} events; semantic math nodes, event references, times and path bounds checked")

if __name__=="__main__": main()
