#!/usr/bin/env python3
"""Transcribe audio locally and export segment/word timestamps.

Auto backend: MLX Whisper on Apple Silicon; faster-whisper elsewhere.
"""
import argparse, json, platform
from pathlib import Path


def normalize_mlx(result, audio_path, language_hint):
    normalized = {
        "audio_file": audio_path.name,
        "backend": "mlx-whisper",
        "language": result.get("language") or language_hint or "auto",
        "segments": []
    }
    for seg in result.get("segments", []):
        words = []
        for word in seg.get("words", []) or []:
            words.append({
                "text": str(word.get("word", word.get("text", ""))),
                "start": round(float(word.get("start", seg.get("start", 0))), 3),
                "end": round(float(word.get("end", seg.get("end", 0))), 3),
                "probability": word.get("probability")
            })
        normalized["segments"].append({
            "start": round(float(seg.get("start", 0)), 3),
            "end": round(float(seg.get("end", 0)), 3),
            "text": str(seg.get("text", "")).strip(),
            "words": words
        })
    return normalized


def run_mlx(audio_path, model, language):
    try:
        import mlx_whisper
    except ImportError as exc:
        raise SystemExit("Install MLX Whisper on Apple Silicon: python -m pip install mlx-whisper") from exc
    model = model or "mlx-community/whisper-small-mlx"
    kwargs = {"path_or_hf_repo": model, "word_timestamps": True}
    if language:
        kwargs["language"] = language
    result = mlx_whisper.transcribe(str(audio_path), **kwargs)
    return normalize_mlx(result, audio_path, language), model


def run_faster(audio_path, model, language, device, compute_type):
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise SystemExit("Install faster-whisper: python -m pip install faster-whisper") from exc
    model = model or "small"
    whisper = WhisperModel(model, device=device, compute_type=compute_type)
    segments, info = whisper.transcribe(
        str(audio_path), language=language, beam_size=5,
        word_timestamps=True, vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 350}
    )
    result = {
        "audio_file": audio_path.name,
        "backend": "faster-whisper",
        "language": info.language,
        "language_probability": info.language_probability,
        "segments": []
    }
    for seg in segments:
        words = []
        for word in (seg.words or []):
            words.append({"text": word.word, "start": round(word.start, 3), "end": round(word.end, 3), "probability": word.probability})
        result["segments"].append({"start": round(seg.start,3), "end": round(seg.end,3), "text": seg.text.strip(), "words": words})
    return result, model


def main():
    p = argparse.ArgumentParser()
    p.add_argument("audio", type=Path)
    p.add_argument("--backend", choices=["auto", "mlx", "faster-whisper"], default="auto")
    p.add_argument("--model", default=None, help="MLX model repo or faster-whisper model size")
    p.add_argument("--device", default="cpu", help="faster-whisper device; cpu or cuda")
    p.add_argument("--compute-type", default="int8", help="faster-whisper compute type")
    p.add_argument("--output", type=Path, default=Path("transcript.json"))
    p.add_argument("--language", default=None, help="Optional language hint, e.g. en or hi; omit to auto-detect")
    args = p.parse_args()

    backend = args.backend
    if backend == "auto":
        backend = "mlx" if platform.system() == "Darwin" and platform.machine().lower() in {"arm64", "aarch64"} else "faster-whisper"
    if backend == "mlx":
        result, model = run_mlx(args.audio, args.model, args.language)
    else:
        result, model = run_faster(args.audio, args.model, args.language, args.device, args.compute_type)
    result["model"] = model
    result["language_hint"] = args.language or "auto"
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Transcript saved: {args.output} (backend={backend}, model={model})")
    for s in result["segments"]:
        print(f"[{s['start']:6.2f}-{s['end']:6.2f}] {s['text']}")

if __name__ == "__main__":
    main()
