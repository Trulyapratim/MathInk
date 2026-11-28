#!/usr/bin/env python3
"""Minimal semantic-math layout and reference-conditioned ink renderer.

The renderer uses real glyph ink/time maps extracted from the provided PW
sample for shared characters, plus hand-drawn paths for missing math symbols.
It deliberately refuses to serialize radical/power/subscript structure as text.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
from typing import Any
import json
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent
BANK = ROOT / "assets/teacher_glyph_bank"

REFERENCE_FILES = {
    "d": ["d_1.npz", "d_2.npz"], "s": ["s_1.npz"],
    "t": ["t_1.npz", "t_2.npz", "t_3.npz", "t_4.npz", "t_5.npz", "t_6.npz"],
    "v": ["v_1.npz"], "0": ["0_1.npz"], "1": ["1_1.npz"],
    "2": ["2_1.npz", "2_2.npz"], "3": ["3_1.npz", "3_2.npz"],
    "4": ["4_1.npz"], "6": ["6_1.npz"],
    "=": ["equals_1.npz", "equals_2.npz", "equals_3.npz"],
    "-": ["minus_1.npz", "minus_2.npz", "minus_3.npz"],
    "(": ["left_paren_1.npz"], ")": ["right_paren_1.npz"],
    "⇒": ["implies_1.npz", "implies_2.npz"], "²": ["sup2_1.npz"]
}

@dataclass
class InkGlyph:
    alpha: np.ndarray       # 8-bit alpha
    reveal: np.ndarray      # 0..1 write order; NaN means transparent
    reference: bool

    @property
    def bbox(self):
        ys, xs = np.where(self.alpha > 6)
        if len(xs) == 0: return (0,0,1,1)
        return (int(xs.min()), int(ys.min()), int(xs.max()+1), int(ys.max()+1))

    @property
    def width(self): return self.alpha.shape[1]
    @property
    def height(self): return self.alpha.shape[0]


def _trim(alpha: np.ndarray, reveal: np.ndarray, pad: int = 1):
    ys,xs=np.where(alpha>6)
    if not len(xs): return alpha,reveal
    x0=max(0,int(xs.min())-pad); x1=min(alpha.shape[1],int(xs.max())+1+pad)
    y0=max(0,int(ys.min())-pad); y1=min(alpha.shape[0],int(ys.max())+1+pad)
    return alpha[y0:y1,x0:x1],reveal[y0:y1,x0:x1]


def _reference_glyph(ch: str, variant_index: int = 0) -> InkGlyph | None:
    filenames=REFERENCE_FILES.get(ch)
    if not filenames: return None
    filename=filenames[variant_index % len(filenames)]
    path=BANK/filename
    if not path.exists(): return None
    data=np.load(path)
    alpha=data["alpha"].astype(np.uint8)
    reveal=data["reveal"].astype(np.float32)
    reveal[alpha<=6]=np.nan
    alpha,reveal=_trim(alpha,reveal)
    return InkGlyph(alpha,reveal,True)


def _smooth_points(points, samples=8):
    # Catmull-Rom interpolation through hand-authored points to avoid ruler-like lines.
    pts=[np.array(p,dtype=float) for p in points]
    if len(pts)<3: return pts
    out=[]
    for i in range(len(pts)-1):
        p0=pts[max(i-1,0)]; p1=pts[i]; p2=pts[i+1]; p3=pts[min(i+2,len(pts)-1)]
        for j in range(samples):
            t=j/samples; t2=t*t; t3=t2*t
            q=0.5*((2*p1)+(-p0+p2)*t+(2*p0-5*p1+4*p2-p3)*t2+(-p0+3*p1-3*p2+p3)*t3)
            out.append(q)
    out.append(pts[-1])
    return out


def _custom_glyph(ch: str, scale=1.0, variant_index: int = 0) -> InkGlyph | None:
    """Small hand-authored paths for characters missing from the sample bank.

    These are deliberately drawn in the same thin, slightly irregular ink weight
    as the extracted PW sample. The paths are not a font and are kept compact so
    mathematical operators do not dominate the teacher's original glyphs.
    """
    W,H=76,90
    canvas=Image.new("L",(W*4,H*4),0)
    draw=ImageDraw.Draw(canvas)
    paths=[]
    if ch=="x":
        # Compact lowercase x, not a capital-height X. Two independently written
        # strokes with an off-centre crossing and a small writer-to-writer variation.
        if variant_index % 2 == 0:
            paths=[[(25,34),(31,39),(36,46),(43,53),(51,61)],
                   [(52,33),(46,40),(42,46),(35,53),(28,63)]]
        else:
            paths=[[(23,33),(31,40),(38,48),(46,56),(53,62)],
                   [(53,35),(47,41),(40,48),(34,56),(25,64)]]
    elif ch=="y":
        # Lowercase y: small shoulder and a clear descender, with varied pen entry.
        if variant_index % 2 == 0:
            paths=[[(19,28),(25,39),(31,50),(39,55),(46,48),(54,34)],
                   [(54,34),(52,47),(48,61),(41,73),(31,81),(21,82)]]
        else:
            paths=[[(20,27),(26,40),(34,52),(41,55),(48,45),(55,32)],
                   [(55,32),(53,47),(49,62),(41,75),(30,83),(20,82)]]
    elif ch=="+":
        paths=[[(17,48),(28,47),(39,47),(51,46),(62,45)],
               [(40,27),(40,38),(39,50),(39,63)]]
    elif ch=="5":
        paths=[[(59,18),(45,18),(30,19),(27,42),(42,41),(55,48),(59,60),(53,72),(40,78),(25,72)]]
    elif ch=="9":
        # Loop then the descending tail, as a natural writing sequence.
        paths=[[(52,35),(47,22),(35,18),(24,24),(22,37),(30,47),(42,48),(52,40)],
               [(52,40),(55,53),(49,67),(38,79)]]
    elif ch=="u":
        paths=[[(20,29),(20,51),(24,68),(35,73),(47,68),(55,53),(56,29)]]
    elif ch=="n":
        paths=[[(20,72),(20,29)],[(20,50),(31,34),(43,31),(55,40),(57,72)]]
    elif ch=="i":
        paths=[[(38,36),(38,72)],[(38,22),(39,23)]]
    elif ch=="z":
        paths=[[(20,31),(57,30),(21,70),(59,70)]]
    else:
        return None

    # High-resolution rendering followed by downsampling gives smooth, ink-like edges.
    widths=[4.2,3.8,4.0]
    for i,path in enumerate(paths):
        smooth=_smooth_points(path,12)
        coords=[(int(p[0]*4),int(p[1]*4)) for p in smooth]
        width=widths[min(i,len(widths)-1)]
        draw.line(coords,fill=255,width=round(width*4),joint="curve")
        r=width*2
        for px,py in (coords[0],coords[-1]):
            draw.ellipse((px-r,py-r,px+r,py+r),fill=255)

    canvas=canvas.resize((W,H),Image.Resampling.LANCZOS)
    alpha=np.array(canvas,dtype=np.uint8)
    reveal=np.full((H,W),np.nan,dtype=np.float32)
    for k,path in enumerate(paths):
        sm=_smooth_points(path,12)
        seg_lengths=[math.dist(sm[i],sm[i+1]) for i in range(len(sm)-1)]
        cums=np.cumsum([0.0]+seg_lengths); total=max(cums[-1],1e-6)
        for j,(a,b) in enumerate(zip(sm[:-1],sm[1:])):
            steps=max(2,int(math.dist(a,b)*2.0))
            for q in range(steps+1):
                f=q/steps; px=a[0]+(b[0]-a[0])*f; py=a[1]+(b[1]-a[1])*f
                x0=max(0,int(px)-4); x1=min(W,int(px)+5)
                y0=max(0,int(py)-4); y1=min(H,int(py)+5)
                ys,xs=np.where(alpha[y0:y1,x0:x1]>6)
                value=(k + (cums[j]+seg_lengths[j]*f)/total)/len(paths)
                for yy,xx in zip(ys,xs):
                    ay,ax=y0+yy,x0+xx
                    if (ax-px)**2+(ay-py)**2 <= 16:
                        old=reveal[ay,ax]
                        if not np.isfinite(old) or value<old:
                            reveal[ay,ax]=value
    reveal[(alpha>6)&~np.isfinite(reveal)]=0.99
    alpha,reveal=_trim(alpha,reveal)
    return InkGlyph(alpha,reveal,False)


def glyph(ch: str, variant_index: int = 0) -> InkGlyph:
    g=_reference_glyph(ch,variant_index)
    if g is not None: return g
    g=_custom_glyph(ch,variant_index=variant_index)
    if g is not None: return g
    raise ValueError(f"No teacher/reference or custom stroke glyph for {ch!r}; refusing text fallback")


def row_measure(node: dict, size: float) -> tuple[float,float,float]:
    kind=node.get("type")
    if kind=="row":
        m=[row_measure(c,size) for c in node["children"]]
        return sum(x[0] for x in m)+max(0,len(m)-1)*size*0.07, max([x[1] for x in m] or [size]), max([x[2] for x in m] or [size*0.25])
    if kind in ("symbol","operator","text"):
        val=node["value"]
        if val in ("−","-"): val="-"
        if val=="⇒": val="⇒"
        if val==" ": return size*0.3,size,size*0.2
        total=0
        for ch in val:
            if ch == " ":
                total += size * 0.32
                continue
            g=glyph(ch)
            total += g.width * (size/58.0) + size*0.035
        return total,size,size*0.22
    if kind=="fence":
        ow=row_measure({"type":"symbol","value":node["open"]},size)[0]
        bw=row_measure(node["body"],size)[0]
        cw=row_measure({"type":"symbol","value":node["close"]},size)[0]
        return ow+bw+cw,size*1.05,size*0.25
    if kind in ("superscript","subscript"):
        bw=row_measure(node["base"],size)[0]
        sw,_,_=row_measure(node["script"],size*0.58)
        return bw+sw*0.82,size*1.25,size*0.38
    if kind=="radical":
        rw,_,_=row_measure(node["radicand"],size)
        return size*0.72+rw+size*0.08,size*1.15,size*0.22
    if kind=="radical_open":
        # Reserve the hook and a short initial vinculum; a later append event
        # extends the bar across the newly written radicand.
        return size*0.80,size*1.15,size*0.22
    if kind=="fraction":
        nw,_,_=row_measure(node["numerator"],size*0.92)
        dw,_,_=row_measure(node["denominator"],size*0.92)
        return max(nw,dw)+size*0.25,size*2.0,size*0.35
    if kind=="placeholder": return size*0.2,size,size*0.2
    raise ValueError(f"Unsupported MathInk node: {kind}")


class MathInkRenderer:
    def __init__(self, canvas_size: tuple[int,int]):
        self.width,self.height=canvas_size
        self.placements=[]
        self.paths=[]
        self.items=[]
        self.glyph_cursors={}

    def add_glyph(self,ch,x,baseline,size,variant=None):
        occurrence=self.glyph_cursors.get(ch,0)
        self.glyph_cursors[ch]=occurrence+1
        g=glyph(ch,occurrence if variant is None else variant)
        factor=size/58.0
        w=max(1,round(g.width*factor)); h=max(1,round(g.height*factor))
        alpha=Image.fromarray(g.alpha,"L").resize((w,h),Image.Resampling.LANCZOS)
        reveal=Image.fromarray(np.uint8(np.nan_to_num(g.reveal,nan=1.0)*255),"L").resize((w,h),Image.Resampling.NEAREST)
        # baseline align every glyph; sample glyph proportions supply ascenders/descenders
        top=round(baseline-h*0.88)
        placement={"ch":ch,"x":round(x),"y":top,"alpha":alpha,"reveal":reveal,"width":w,"height":h,"reference":g.reference}
        self.placements.append(placement)
        self.items.append(("glyph",placement))
        return w

    def _custom_path(self, points, width=3, start_progress=0.0, end_progress=1.0):
        path={"points":points,"width":width,"start_progress":start_progress,"end_progress":end_progress}
        self.paths.append(path)
        self.items.append(("path",path))

    def _draw_node(self,node,x,baseline,size):
        kind=node["type"]
        if kind=="row":
            cursor=x
            for child in node["children"]:
                w=self._draw_node(child,cursor,baseline,size)
                cursor += w + size*0.07
            return cursor-x-size*0.07 if node["children"] else 0
        if kind in ("symbol","operator","text"):
            val=node["value"]
            if val in ("−","–"): val="-"
            if val=="⇒":
                return self.add_glyph("⇒",x,baseline,size)
            cursor=x
            for ch in val:
                if ch==" ": cursor+=size*0.32; continue
                cursor+=self.add_glyph(ch,cursor,baseline,size)+size*0.035
            return cursor-x-size*0.035 if val else 0
        if kind=="fence":
            ow=self.add_glyph(node["open"],x,baseline,size)
            bw=self._draw_node(node["body"],x+ow+size*0.04,baseline,size)
            cw=self.add_glyph(node["close"],x+ow+size*0.04+bw+size*0.04,baseline,size)
            return ow+bw+cw+size*0.08
        if kind in ("superscript","subscript"):
            base_w=self._draw_node(node["base"],x,baseline,size)
            script_size=size*0.58
            sx=x+base_w-size*0.02
            sy=baseline-size*0.63 if kind=="superscript" else baseline+size*0.36
            script_node=node["script"]
            # The PW reference contains a dedicated handwritten superscript 2.
            # Use that specimen for powers instead of shrinking an ordinary 2.
            if kind=="superscript" and script_node.get("type")=="symbol" and script_node.get("value")=="2":
                sw=self.add_glyph("²",sx,sy,script_size)
            else:
                sw=self._draw_node(script_node,sx,sy,script_size)
            return base_w+sw*0.82
        if kind=="radical":
            rad_w,_,_=row_measure(node["radicand"],size)
            root_w=size*0.72
            # Hand-drawn radical hook; the vinculum spans the entire radicand.
            ytop=baseline-size*0.98
            hook=[(x+size*0.02,baseline-size*0.42),
                  (x+size*0.17,baseline-size*0.25),
                  (x+size*0.29,baseline-size*0.72),
                  (x+size*0.43,ytop)]
            bar=[(x+size*0.43,ytop),(x+root_w+rad_w+size*0.05,ytop+1.0)]
            # Natural gesture order: make the radical hook, write the radicand,
            # then extend the vinculum over what was written.
            self._custom_path(hook,width=max(2.2,size*0.055))
            self._draw_node(node["radicand"],x+root_w,baseline-size*0.04,size)
            self._custom_path(bar,width=max(2.0,size*0.045))
            return root_w+rad_w+size*0.08
        if kind=="radical_open":
            # Stage 1 of a teacher's radical gesture: write only the hook and
            # a short starter bar. The next append_radical_term event writes
            # the radicand and extends this vinculum.
            root_w=size*0.72
            ytop=baseline-size*0.98
            hook=[(x+size*0.02,baseline-size*0.42),
                  (x+size*0.17,baseline-size*0.25),
                  (x+size*0.29,baseline-size*0.72),
                  (x+size*0.43,ytop)]
            starter_bar=[(x+size*0.43,ytop),(x+root_w,ytop+0.6)]
            self._custom_path(hook,width=max(2.2,size*0.055))
            self._custom_path(starter_bar,width=max(2.0,size*0.045))
            return root_w+size*0.08
        if kind=="fraction":
            nw,_,_=row_measure(node["numerator"],size*0.92)
            dw,_,_=row_measure(node["denominator"],size*0.92)
            w=max(nw,dw)+size*0.22
            self._draw_node(node["numerator"],x+(w-nw)/2,baseline-size*0.42,size*0.92)
            # Fraction bar is a separate teacher gesture.
            self._custom_path([(x+size*0.02,baseline+size*0.03),(x+w-size*0.02,baseline+size*0.01)],width=max(2.0,size*0.05))
            self._draw_node(node["denominator"],x+(w-dw)/2,baseline+size*0.78,size*0.92)
            return w
        raise ValueError(f"Unsupported MathInk node: {kind}")

    def layout(self,node,x,y,size):
        self.placements=[]; self.paths=[]; self.items=[]; self.glyph_cursors={}
        self._draw_node(node,x,y,size)
        return self

    def _background(self, background):
        return background.convert("RGBA") if background else Image.new("RGBA",(self.width,self.height),(255,255,255,255))

    def render_static(self,background: Image.Image | None=None,ink=(14,14,14,245)) -> Image.Image:
        out=self._background(background)
        overlay=Image.new("RGBA",(self.width,self.height),(0,0,0,0))
        for kind,item in self.items:
            if kind=="glyph":
                glyph_img=Image.new("RGBA",(item["width"],item["height"]),ink[:3]+(0,))
                glyph_img.putalpha(item["alpha"].point(lambda a:int(a*ink[3]/255)))
                overlay.alpha_composite(glyph_img,(item["x"],item["y"]))
            else:
                pts=[(round(a),round(b)) for a,b in item["points"]]
                smoothed=_smooth_points(pts, samples=8)
                d=ImageDraw.Draw(overlay)
                d.line([(round(a),round(b)) for a,b in smoothed],fill=ink,width=max(2,round(item["width"])),joint="curve")
        out.alpha_composite(overlay)
        return out

    @staticmethod
    def _partial_polyline(points, progress):
        pts=_smooth_points([(float(x),float(y)) for x,y in points],samples=8)
        if progress >= 1: return pts
        if progress <= 0 or len(pts)<2: return []
        lengths=[math.dist(pts[i],pts[i+1]) for i in range(len(pts)-1)]
        total=sum(lengths)
        target=total*progress
        out=[pts[0]]
        walked=0.0
        for i,length in enumerate(lengths):
            if walked+length <= target:
                out.append(pts[i+1]); walked+=length
                continue
            frac=max(0.0,min(1.0,(target-walked)/max(length,1e-9)))
            a,b=pts[i],pts[i+1]
            out.append((a[0]+(b[0]-a[0])*frac,a[1]+(b[1]-a[1])*frac))
            break
        return out

    def render_progress(self, progress: float, background: Image.Image | None=None, ink=(14,14,14,245)) -> Image.Image:
        """Reveal strokes and glyphs in the exact traversal order of the math layout tree."""
        progress=max(0.0,min(1.0,float(progress)))
        out=self._background(background)
        overlay=Image.new("RGBA",(self.width,self.height),(0,0,0,0))
        total=max(1,len(self.items))
        for idx,(kind,item) in enumerate(self.items):
            local=max(0.0,min(1.0,progress*total-idx))
            if local<=0: continue
            if kind=="path":
                pts=self._partial_polyline(item["points"],local)
                if len(pts)>=2:
                    d=ImageDraw.Draw(overlay)
                    d.line([(round(a),round(b)) for a,b in pts],fill=ink,width=max(2,round(item["width"])),joint="curve")
            else:
                a=np.asarray(item["alpha"],dtype=np.uint8)
                r=np.asarray(item["reveal"],dtype=np.uint8)
                visible=(r <= int(local*255)).astype(np.uint8)*a
                glyph_img=Image.new("RGBA",(item["width"],item["height"]),ink[:3]+(0,))
                glyph_img.putalpha(Image.fromarray((visible.astype(np.float32)*(ink[3]/255)).astype(np.uint8),"L"))
                overlay.alpha_composite(glyph_img,(item["x"],item["y"]))
        out.alpha_composite(overlay)
        return out


def main():
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument("--plan",type=Path,default=ROOT/"plans/math_ink_plan.json")
    ap.add_argument("--background",type=Path,default=ROOT/"assets/question_bg.png")
    ap.add_argument("--output",type=Path,default=ROOT/"output/math_ink_static_preview.png")
    args=ap.parse_args()
    plan=json.loads(args.plan.read_text())
    event=next(e for e in plan["events"] if e["id"]=="write_general_2d_distance_formula")
    bg=Image.open(args.background).convert("RGBA")
    # Derive canvas from the actual source asset (the supplied PDF page is 16:9).
    canvas=(1280,round(1280*bg.height/bg.width))
    renderer=MathInkRenderer(canvas)
    bg=bg.resize(canvas,Image.Resampling.LANCZOS)
    renderer.layout(event["layout"],x=345,y=590,size=43)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    renderer.render_static(bg).convert("RGB").save(args.output)
    print(f"Saved {args.output}; {len(renderer.placements)} actual/custom glyphs and {len(renderer.paths)} structural paths")

if __name__=="__main__": main()
