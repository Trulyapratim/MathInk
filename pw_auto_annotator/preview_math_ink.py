#!/usr/bin/env python3
"""Render a MathInk expression as a pen-order preview, optionally with its audio phrase."""
from __future__ import annotations
import argparse, json, subprocess
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from math_ink_engine import MathInkRenderer, ROOT


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--plan',type=Path,default=ROOT/'plans/math_ink_plan.json')
    ap.add_argument('--event',default='write_general_2d_distance_formula')
    ap.add_argument('--background',type=Path,default=ROOT/'assets/question_bg.png')
    ap.add_argument('--audio',type=Path,default=ROOT/'assets/Audio.mpeg')
    ap.add_argument('--audio-start',type=float,default=None)
    ap.add_argument('--audio-end',type=float,default=None)
    ap.add_argument('--x',type=int,default=345)
    ap.add_argument('--baseline',type=int,default=590)
    ap.add_argument('--size',type=int,default=43)
    ap.add_argument('--fps',type=int,default=24)
    ap.add_argument('--output',type=Path,default=ROOT/'output/formula_writing_preview.mp4')
    ap.add_argument('--silent',action='store_true',help='Do not mux the narration segment')
    args=ap.parse_args()

    plan=json.loads(args.plan.read_text())
    event=next((e for e in plan['events'] if e.get('id')==args.event),None)
    if event is None or 'layout' not in event:
        raise SystemExit(f'Event {args.event!r} does not contain a MathInk layout')
    start=event['start'] if args.audio_start is None else args.audio_start
    end=event['end'] if args.audio_end is None else args.audio_end
    duration=end-start
    if duration<=0: raise SystemExit('Invalid audio interval')

    bg=Image.open(args.background).convert('RGBA')
    # Keep the original slide aspect ratio; the supplied question PDF page is 16:9.
    width=1280
    height=round(width*bg.height/bg.width)
    bg=bg.resize((width,height),Image.Resampling.LANCZOS)
    renderer=MathInkRenderer((width,height)).layout(event['layout'],args.x,args.baseline,args.size)

    args.output.parent.mkdir(parents=True,exist_ok=True)
    silent_path=args.output.with_name(args.output.stem+'_silent.mp4')
    frames=max(2,round(duration*args.fps))
    writer=cv2.VideoWriter(str(silent_path),cv2.VideoWriter_fourcc(*'mp4v'),args.fps,(width,height))
    if not writer.isOpened(): raise SystemExit('Could not open MP4 writer')
    bg_rgb=np.asarray(bg.convert('RGB'))
    try:
        for i in range(frames):
            progress=i/(frames-1)
            frame=np.asarray(renderer.render_progress(progress,bg).convert('RGB'))[:,:,::-1]
            writer.write(frame)
    finally:
        writer.release()

    if args.silent:
        silent_path.replace(args.output)
    else:
        if not args.audio.exists(): raise SystemExit(f'Audio not found: {args.audio}')
        cmd=['ffmpeg','-y','-v','error','-i',str(silent_path),'-ss',str(start),'-i',str(args.audio),'-t',f'{duration:.6f}',
             '-map','0:v:0','-map','1:a:0','-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p',
             '-c:a','aac','-b:a','160k','-shortest',str(args.output)]
        subprocess.run(cmd,check=True)
        silent_path.unlink(missing_ok=True)
    print(f'Rendered {args.output} ({frames} frames, {width}x{height}, {args.fps} fps)')

if __name__=='__main__': main()
