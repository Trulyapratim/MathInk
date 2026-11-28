#!/usr/bin/env python3
"""Extract question text and word bounding boxes from a clean slide image."""
import argparse, json
from pathlib import Path
import pytesseract
from pytesseract import Output
from PIL import Image


def main():
    p=argparse.ArgumentParser()
    p.add_argument('image',type=Path)
    p.add_argument('--output',type=Path,default=Path('question_ocr.json'))
    args=p.parse_args()
    image=Image.open(args.image).convert('RGB')
    data=pytesseract.image_to_data(image,output_type=Output.DICT,config='--psm 6')
    words=[]
    for i, raw in enumerate(data['text']):
        text=raw.strip()
        if not text:
            continue
        try: conf=float(data['conf'][i])
        except (ValueError,TypeError): conf=-1
        words.append({'text':text,'confidence':round(conf,2),'bbox':[int(data['left'][i]),int(data['top'][i]),int(data['width'][i]),int(data['height'][i])]})
    payload={'image':args.image.name,'width':image.width,'height':image.height,'text':' '.join(w['text'] for w in words),'words':words}
    args.output.write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding='utf-8')
    print(payload['text'])
    print(f"Saved {args.output}; {len(words)} OCR tokens")
if __name__=='__main__': main()
