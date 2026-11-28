#!/usr/bin/env python3
"""Deterministic verifier for the provided two-point distance question."""
import argparse, json, re
from pathlib import Path
import sympy as sp


def solve(text: str):
    pairs=re.findall(r'\(\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\)', text)
    if len(pairs)<2:
        raise ValueError('Could not detect two coordinate pairs in OCR text.')
    (x1,y1),(x2,y2)=pairs[:2]
    x1,y1,x2,y2=map(sp.Rational,(x1,y1,x2,y2))
    dx=sp.simplify(x2-x1); dy=sp.simplify(y2-y1)
    squared=sp.simplify(dx**2+dy**2)
    distance=sp.simplify(sp.sqrt(squared))
    return {
      'points':[[str(x1),str(y1)],[str(x2),str(y2)]],
      'delta_x':str(dx),'delta_y':str(dy),
      'squared_distance':str(squared),
      'distance_exact':str(distance),
      'distance_numeric':float(distance.evalf()),
      'is_integer_distance':bool(distance.is_Integer)
    }

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--text',type=str,default=None)
    p.add_argument('--ocr-json',type=Path,default=None)
    p.add_argument('--output',type=Path,default=Path('math_check.json'))
    a=p.parse_args()
    if a.text is None and a.ocr_json is None: p.error('Provide --text or --ocr-json')
    text=a.text if a.text is not None else json.loads(a.ocr_json.read_text())['text']
    result=solve(text)
    a.output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
