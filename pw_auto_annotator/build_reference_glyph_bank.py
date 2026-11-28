#!/usr/bin/env python3
"""Cut a small writer-specific glyph bank from the supplied PW sample.

Boxes are expressed in the downscaled analysis-crop coordinates recorded in
assets/reference_ink/profile.json. This is an explicitly curated exemplar bank,
not automatic handwriting recognition.
"""
from pathlib import Path
import json
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
REF = ROOT / "assets/reference_ink"
OUT = ROOT / "assets/teacher_glyph_bank"

# x1,y1,x2,y2 on teacher_ink_grid.jpg (analysis crop at 0.5x, ROI 200,330..)
# Multiple variants are kept where the teacher naturally wrote a symbol twice.
BOXES = {
    # Carefully curated writer-specific crops. Several variants are retained for
    # repeated symbols so the output does not stamp the exact same glyph each time.
    "d": [(185, 38, 222, 94), (175, 108, 220, 160)],
    "s": [(220, 42, 258, 92)],
    "t": [(468, 48, 506, 106), (220, 108, 260, 160), (434, 108, 475, 164),
          (575, 108, 615, 165), (420, 195, 465, 265), (220, 310, 270, 370)],
    "v": [(82, 38, 130, 102)],
    "0": [(724, 112, 773, 168)],
    "1": [(365, 108, 391, 160)],
    "2": [(435, 45, 474, 108), (393, 108, 432, 164)],
    "3": [(606, 48, 644, 108), (375, 195, 420, 265)],
    "4": [(510, 195, 556, 265)],
    "6": [(374, 45, 414, 108)],
    "=": [(130, 48, 176, 84), (665, 115, 710, 158), (685, 210, 725, 250)],
    "-": [(548, 61, 584, 88), (490, 115, 530, 145), (555, 210, 598, 240)],
    "(": [(472, 188, 512, 278)],
    ")": [(630, 188, 670, 278)],
    "implies": [(292, 42, 358, 103), (230, 195, 306, 240)],
    "sup2": [(668, 20, 709, 70)]
}


def main():
    mask = np.array(Image.open(REF / "teacher_ink_mask.png").convert("L")) > 0
    rgba = np.array(Image.open(REF / "teacher_ink_layer.png").convert("RGBA"))
    timing = np.load(REF / "teacher_ink_timing.npz")
    first_seen = timing["first_seen"]
    profile = json.loads((REF / "profile.json").read_text())
    if mask.shape != first_seen.shape or rgba.shape[:2] != mask.shape:
        raise SystemExit("Mask/timing profile dimensions do not agree")
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {"source": profile["source"], "analysis_scale": profile["analysis_scale"], "roi": profile["source_roi_xyxy"], "coordinate_system": "teacher_ink_grid.jpg pixels", "glyphs": {}}
    cards=[]
    for char, boxes in BOXES.items():
        entries=[]
        for i,(x1,y1,x2,y2) in enumerate(boxes):
            x1=max(0,x1); y1=max(0,y1); x2=min(mask.shape[1],x2); y2=min(mask.shape[0],y2)
            m=mask[y1:y2,x1:x2]
            a=rgba[y1:y2,x1:x2,3]
            tm=first_seen[y1:y2,x1:x2].copy()
            tm[~m]=65535
            if int(m.sum()) < 12:
                continue
            valid=tm[m]
            valid=valid[valid != 65535]
            lo=int(valid.min()) if len(valid) else 0
            hi=int(valid.max()) if len(valid) else lo
            normalized=np.zeros(tm.shape,dtype=np.float32)
            if hi>lo:
                normalized[m]=(tm[m].astype(np.float32)-lo)/(hi-lo)
            else:
                normalized[m]=1.0
            name=f"{char.replace('=','equals').replace('-','minus').replace('(','left_paren').replace(')','right_paren')}_{i+1}"
            path=OUT/f"{name}.npz"
            np.savez_compressed(path, alpha=a, reveal=normalized, mask=m.astype(np.uint8), first_seen=tm, source_fps=np.float32(profile["fps"]))
            entries.append({"file":path.name,"bbox": [x1,y1,x2,y2],"pixels":int(m.sum()),"first_seen_frame":lo,"last_seen_frame":hi,"variants":len(boxes)})
            # preview card on white background; 2x for visual inspection
            glyph=Image.fromarray(np.dstack([np.zeros_like(a),np.zeros_like(a),np.zeros_like(a),a]).astype(np.uint8),"RGBA")
            glyph.thumbnail((130,105))
            card=Image.new("RGB",(160,145),"white")
            bg=Image.new("RGBA",glyph.size,"white"); bg.alpha_composite(glyph); card.paste(bg.convert("RGB"),(15+(130-glyph.width)//2,25+(105-glyph.height)//2))
            ImageDraw.Draw(card).text((8,6),f"{char} / {i+1}",fill="black")
            cards.append(card)
        manifest["glyphs"][char]=entries
    (OUT/"manifest.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n")
    if cards:
        cols=5; rows=(len(cards)+cols-1)//cols
        sheet=Image.new("RGB",(cols*160,rows*145),(235,235,235))
        for j,c in enumerate(cards): sheet.paste(c,((j%cols)*160,(j//cols)*145))
        sheet.save(OUT/"contact_sheet.jpg",quality=95)
    print(f"Saved {sum(len(v) for v in manifest['glyphs'].values())} writer-specific glyph exemplars to {OUT}")

if __name__=="__main__": main()
