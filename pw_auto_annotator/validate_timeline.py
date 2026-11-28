#!/usr/bin/env python3
"""Validate annotation event anchors against the timestamped ASR transcript."""
import argparse, json, re, sys, unicodedata
from pathlib import Path


def tokens(text):
    # Include Unicode letters, combining marks (important for Devanagari), and numbers.
    result, current = [], []
    for ch in text.casefold():
        if unicodedata.category(ch)[0] in {"L", "M", "N"}:
            current.append(ch)
        elif current:
            result.append("".join(current))
            current = []
    if current:
        result.append("".join(current))
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--transcript',type=Path,required=True)
    p.add_argument('--math-check',type=Path,default=None)
    p.add_argument('--duration',type=float,required=True)
    a=p.parse_args()
    plan=json.loads(a.plan.read_text(encoding='utf-8'))
    tr=json.loads(a.transcript.read_text(encoding='utf-8'))
    words=[]
    has_word_timestamps = any(seg.get('words') for seg in tr.get('segments',[]))
    for seg in tr.get('segments',[]):
        if seg.get('words'):
            for w in seg['words']:
                words.append({'token':tokens(w.get('text','')),'start':w['start'],'end':w['end'],'raw':w.get('text','')})
        else:
            for tok in tokens(seg.get('text','')):
                words.append({'token':[tok],'start':seg['start'],'end':seg['end'],'raw':tok})
    flat=[]
    for i,w in enumerate(words):
        for tok in w['token']:
            flat.append({'token':tok,'word_index':i,'start':w['start'],'end':w['end']})
    errors=[]; warnings=[]
    for ev in plan.get('events',[]):
        phrase=ev.get('source_phrase','')
        wanted=tokens(phrase)
        if not wanted:
            errors.append(f"{ev.get('id')}: missing source_phrase")
            continue
        match=None
        for i in range(0,len(flat)-len(wanted)+1):
            if [x['token'] for x in flat[i:i+len(wanted)]]==wanted:
                match=(flat[i]['start'],flat[i+len(wanted)-1]['end'])
                break
        if match is None:
            errors.append(f"{ev.get('id')}: phrase not found in ASR transcript: {phrase!r}")
            continue
        pstart,pend=match
        start,end=ev.get('start'),ev.get('end')
        if not has_word_timestamps:
            # Segment-only ASR cannot locate a phrase inside its segment. An
            # event may legitimately occupy only part of the segment, so check
            # overlap instead of requiring it to end at the segment boundary.
            if end < pstart-0.5 or start > pend+0.5:
                warnings.append(f"{ev.get('id')}: event window {start:.2f}-{end:.2f}s does not overlap containing ASR segment {pstart:.2f}-{pend:.2f}s")
        else:
            if start < pstart-1.5 or start > pend+1.5:
                warnings.append(f"{ev.get('id')}: event starts at {start:.2f}s but word anchor is {pstart:.2f}-{pend:.2f}s")
            if end < pend-0.5:
                warnings.append(f"{ev.get('id')}: event ends before its word anchor finishes ({pend:.2f}s)")
            if end > pend+4.0:
                warnings.append(f"{ev.get('id')}: event continues more than 4s after its word anchor ({pend:.2f}s)")
        if end > a.duration+0.25 or start < 0 or end <= start:
            errors.append(f"{ev.get('id')}: timing outside audio duration or invalid")
    if a.math_check:
        check=json.loads(a.math_check.read_text(encoding='utf-8'))
        if str(check.get('distance_exact')) not in {'5','5.0'}:
            errors.append(f"Unexpected checked distance: {check.get('distance_exact')}")
        visible=' '.join(e.get('text') or '' for e in plan.get('events',[]))
        if '5' not in visible:
            warnings.append('Plan text does not visibly include the verified answer 5')
    report={'valid':not errors,'errors':errors,'warnings':warnings,'event_count':len(plan.get('events',[])),'alignment_granularity':'word' if has_word_timestamps else 'segment'}
    print(json.dumps(report,indent=2))
    if errors: sys.exit(1)
if __name__=='__main__': main()
