#!/usr/bin/env python3
"""Check final MP4 streams and compare source/output audio timing by correlation."""
from __future__ import annotations
import argparse
import json
import math
import subprocess
import tempfile
from pathlib import Path
import numpy as np


def probe(path: Path) -> dict:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)
    ], text=True)
    return json.loads(raw)


def decode_mono(path: Path, output: Path, sample_rate: int = 16000) -> np.ndarray:
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(path), "-vn",
        "-ac", "1", "-ar", str(sample_rate), "-f", "f32le", str(output)
    ], check=True)
    return np.fromfile(output, dtype=np.float32)


def window_correlation(source: np.ndarray, output: np.ndarray, t: float,
                        sr: int = 16000, seconds: float = 4.0, max_lag: float = 0.5):
    n = int(seconds * sr)
    margin = int(max_lag * sr)
    start = int(t * sr)
    ref = source[start:start+n]
    if len(ref) != n:
        raise ValueError(f"Source does not contain a full comparison window at {t}s")
    lo = max(0, start-margin)
    hi = min(len(output), start+n+margin)
    search = output[lo:hi]
    # Valid cross-correlation via FFT convolution: search against reversed reference.
    nfft = 1 << (len(search) + n - 2).bit_length()
    corr_full = np.fft.irfft(np.fft.rfft(search, nfft) * np.fft.rfft(ref[::-1], nfft), nfft)
    valid = corr_full[n-1:n-1+len(search)-n+1]
    energy_ref = float(np.sum(ref*ref))
    offsets = np.arange(len(valid)) + lo - start
    allowed = np.abs(offsets) <= margin
    if not np.any(allowed):
        raise ValueError("No candidate offset in the requested search range")
    indices = np.flatnonzero(allowed)
    k = int(indices[np.argmax(valid[allowed])])
    candidate = output[start + int(offsets[k]):start + int(offsets[k]) + n]
    denom = math.sqrt(max(1e-12, energy_ref * float(np.sum(candidate*candidate))))
    return {
        "reference_time_seconds": t,
        "relative_offset_seconds": float(offsets[k] / sr),
        "normalized_correlation": float(valid[k] / denom),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-audio", required=True, type=Path)
    p.add_argument("--video", required=True, type=Path)
    p.add_argument("--output", type=Path, default=Path("output/media_qa_report.json"))
    a = p.parse_args()

    source_probe = probe(a.source_audio)
    video_probe = probe(a.video)
    video_stream = next((s for s in video_probe["streams"] if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in video_probe["streams"] if s.get("codec_type") == "audio"), None)
    errors=[]
    if not video_stream or not audio_stream:
        errors.append("Final MP4 must contain both video and audio streams")
        report={"valid":False,"errors":errors}
    else:
        fps_text=video_stream.get("avg_frame_rate", "0/1")
        num,den=(int(x) for x in fps_text.split("/"))
        fps=num/den if den else 0
        with tempfile.TemporaryDirectory(prefix="pw_media_qa_") as td:
            src=decode_mono(a.source_audio,Path(td)/"source.raw")
            out=decode_mono(a.video,Path(td)/"output.raw")
            sr=16000
            windows=[5,20,35,40,45,55,65]
            correlations=[window_correlation(src,out,t,sr=sr) for t in windows]
        src_duration=len(src)/sr
        output_audio_duration=len(out)/sr
        vdur=float(video_stream.get("duration",0))
        adur=float(audio_stream.get("duration",0))
        av_delta=abs(vdur-adur)
        max_lag=max(abs(x["relative_offset_seconds"]) for x in correlations)
        min_corr=min(x["normalized_correlation"] for x in correlations)
        if fps <= 0: errors.append("Video frame rate could not be determined")
        if av_delta > (1/max(fps,1))+1e-6: errors.append("Audio/video stream duration delta exceeds one frame")
        if max_lag > 1/sr: errors.append("Decoded audio has a measurable relative timing offset")
        if min_corr < 0.98: errors.append("Audio waveform similarity is below the QA threshold")
        report={
            "valid":not errors,
            "errors":errors,
            "video":{"codec":video_stream.get("codec_name"),"width":video_stream.get("width"),"height":video_stream.get("height"),"avg_frame_rate":fps_text,"duration_seconds":vdur},
            "audio":{"codec":audio_stream.get("codec_name"),"sample_rate":audio_stream.get("sample_rate"),"channels":audio_stream.get("channels"),"stream_duration_seconds":adur},
            "decoded_audio":{"sample_rate":sr,"source_duration_seconds":src_duration,"output_duration_seconds":output_audio_duration},
            "av_duration_delta_seconds":av_delta,
            "audio_correlation_windows":correlations,
            "max_measured_audio_offset_seconds":max_lag,
            "minimum_normalized_correlation":min_corr,
            "interpretation":"Audio speed/timing is preserved when the decoded source and output waveform windows align with zero relative offset. Correlation below 1.0 is expected after AAC lossy encoding."
        }
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))
    if not report["valid"]:
        raise SystemExit(1)

if __name__=="__main__":
    main()
