#!/usr/bin/env python3
"""Build the complete, reviewable MathInk timeline for the supplied PW lesson."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "plans/full_lesson_math_ink_plan.json"

def sym(v): return {"type": "symbol", "value": str(v)}
def op(v): return {"type": "operator", "value": str(v)}
def row(*xs): return {"type": "row", "children": list(xs)}
def sub(base, script): return {"type": "subscript", "base": base, "script": sym(script)}
def sup(base, script="2"): return {"type": "superscript", "base": base, "script": sym(script)}
def fence(*xs): return {"type": "fence", "open": "(", "body": row(*xs), "close": ")"}
def radical(node): return {"type": "radical", "radicand": node}

xy_term = sup(fence(sub(sym("x"), "2"), op("−"), sub(sym("x"), "1")))
yy_term = sup(fence(sub(sym("y"), "2"), op("−"), sub(sym("y"), "1")))
zz_term = sup(fence(sub(sym("z"), "2"), op("−"), sub(sym("z"), "1")))

formula_2d = row(sym("d"), op("="), radical(row(xy_term, op("+"), yy_term)))
append_z = row(op("+"), zz_term)

first_sub_term = sup(fence(sym("4"), op("−"), sym("1")))
second_sub_term = sup(fence(sym("6"), op("−"), sym("2")))
substitution_first = row(sym("d"), op("="), radical(first_sub_term))
append_y = row(op("+"), second_sub_term)

pythagorean = row(op("="), radical(row(sup(sym("3")), op("+"), sup(sym("4")))))
sum_squares = row(op("="), radical(row(sym("9"), op("+"), sym("16"))))
root_25 = row(op("="), radical(sym("25")))
final_answer = row(sym("d"), op("="), sym("5"))

plan = {
    "name": "PW MathInk — full distance-formula lesson",
    "version": "1.0.0",
    "canvas": {"width": 1280, "height": 720, "source_aspect_ratio": "16:9", "preserve_source_aspect_ratio": True},
    "audio": {"source": "assets/Audio.mpeg", "duration_seconds": 70.805, "sample_rate": 48000, "channels": 2, "alignment_granularity": "manually reviewed segment anchors"},
    "style": {"reference_video": "assets/reference_sample_1.mov", "ink": "dark graphite/black", "writer_model": "reference-derived glyph bank plus disclosed synthesized fallbacks"},
    "events": [
        {
            "id": "underline_given_coordinates", "type": "paths", "start": 3.50, "end": 7.10,
            "source_phrase": "points A 1, 2 and 4, 6",
            "paths": [
                {"points": [[659, 111], [674, 113], [696, 111], [715, 112], [731, 111]], "width": 2.4},
                {"points": [[811, 111], [831, 112], [850, 110], [872, 112], [893, 111]], "width": 2.4}
            ],
            "purpose": "Briefly emphasize the two given coordinate pairs without obscuring printed text."
        },
        {
            "id": "write_general_2d_formula", "type": "write_math", "start": 15.45, "end": 24.30,
            "source_phrase": "distance between 2 points is given as under root of x2 minus x1 whole square plus y2 minus y1 whole square",
            "x": 325, "baseline": 420, "size": 39, "layout": formula_2d
        },
        {
            "id": "extend_formula_with_z_term", "type": "append_radical_term", "start": 24.50, "end": 30.45,
            "source_phrase": "If there is z coordinate we will also write plus z2 minus z1 whole square",
            "target_event_id": "write_general_2d_formula", "layout": append_z
        },
        {
            "id": "write_x_coordinate_substitution", "type": "write_math", "start": 31.00, "end": 39.55,
            "source_phrase": "x2 as 4 and we will write as 4 minus 1 whole square",
            "x": 325, "baseline": 525, "size": 39, "layout": substitution_first
        },
        {
            "id": "append_y_coordinate_substitution", "type": "append_radical_term", "start": 39.68, "end": 47.35,
            "source_phrase": "plus y2 is 6 so we will write as 6 minus 2 whole square",
            "target_event_id": "write_x_coordinate_substitution", "layout": append_y
        },
        {
            "id": "write_3_4_squared", "type": "write_math", "start": 47.56, "end": 52.50,
            "source_phrase": "3 square plus 4 square",
            "x": 325, "baseline": 610, "size": 38, "layout": pythagorean
        },
        {
            "id": "write_9_plus_16", "type": "write_math", "start": 52.55, "end": 57.40,
            "source_phrase": "equal to under root of 9 plus 16",
            "x": 565, "baseline": 610, "size": 38, "layout": sum_squares
        },
        {
            "id": "write_root_25", "type": "write_math", "start": 57.58, "end": 61.20,
            "source_phrase": "under root 25",
            "x": 790, "baseline": 610, "size": 38, "layout": root_25
        },
        {
            "id": "write_final_distance", "type": "write_math", "start": 61.40, "end": 65.85,
            "source_phrase": "answer will be d is equal to 5 units",
            "x": 335, "baseline": 682, "size": 38, "layout": final_answer
        },
        {
            "id": "underline_final_distance", "type": "paths", "start": 65.15, "end": 65.85,
            "source_phrase": "5 units",
            "paths": [{"points": [[334, 691], [365, 692], [405, 691], [445, 692], [480, 691]], "width": 2.5}],
            "purpose": "A restrained finishing underline under the written result."
        },
        {
            "id": "circle_option_c", "type": "paths", "start": 66.20, "end": 69.50,
            "source_phrase": "option number C will be the answer",
            "paths": [{"points": [[23, 250], [35, 244], [72, 242], [118, 244], [167, 247], [195, 259], [198, 275], [184, 289], [143, 292], [92, 291], [49, 286], [27, 274], [23, 250]], "width": 2.7}],
            "purpose": "Circle the printed C option using a single slightly irregular pen gesture."
        }
    ],
    "quality_gates": [
        "No raw SQRT/sqrt text or caret-power fallback",
        "The 3D z term is appended inside and extends the radical vinculum",
        "The x and y substitutions are separate spoken actions",
        "Superscript 2 uses the teacher's captured superscript glyph where available",
        "All earlier writing remains visible unless a deliberate erase event is introduced",
        "The C option is circled only after the teacher names it",
        "Original narration is muxed unchanged from time zero",
        "All annotation actions remain within the 70.805-second narration"
    ]
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n")
print(f"Wrote {OUT}")
for e in plan["events"]:
    if e["type"] == "write_math":
        print(f"{e['id']}: {e['start']:.2f}-{e['end']:.2f}s @ ({e['x']},{e['baseline']}) size={e['size']}")
