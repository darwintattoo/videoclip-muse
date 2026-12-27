"""Comprueba la entrega de montar.py y mide el desfase de audio por ventanas."""

from pathlib import Path
import argparse
import hashlib
import json
import math
import subprocess as sp
import wave
import numpy as np

RATE = 12000


def sound(path, ffmpeg):
    raw = sp.check_output(
        [
            ffmpeg,
            "-v",
            "error",
            "-xerror",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-ac",
            "1",
            "-ar",
            str(RATE),
            "-f",
            "f32le",
            "-",
        ]
    )
    return np.frombuffer(raw, "<f4").astype(float)


def window(x, y, a, b):
    i = max(0, a - RATE // 2)
    clip = x[a:b]
    signal = y[i : b + RATE // 2]
    n = len(clip)
    if len(signal) < n or n < 16 or clip @ clip < 1e-9:
        return None
    size = 1 << (len(signal) + n - 1).bit_length()
    cross = np.fft.irfft(np.fft.rfft(signal, size) * np.conj(np.fft.rfft(clip, size)), size)[
        : len(signal) - n + 1
    ]
    energy = np.r_[0.0, np.cumsum(signal**2)]
    cross /= np.sqrt(np.maximum(1e-16, (energy[n:] - energy[:-n]) * (clip @ clip)))
    best = int(cross.argmax())
    return {
        "inicio_s": round(a / RATE, 4),
        "fin_s": round(b / RATE, 4),
        "retardo_ms": round((best + i - a) * 1000 / RATE, 3),
        "correlacion": round(float(cross[best]), 6),
    }


def verify(video, wav, ffmpeg, ffprobe):
    with wave.open(str(wav), "rb") as f:
        sr, ch, n = f.getframerate(), f.getnchannels(), f.getnframes()
    meta = json.loads(
        sp.check_output(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "stream=codec_type,codec_name,width,height,channels,sample_rate,start_time,duration,nb_frames,avg_frame_rate",
                "-of",
                "json",
                str(video),
            ]
        )
    )["streams"]
    (v,) = [s for s in meta if s["codec_type"] == "video"]
    (a,) = [s for s in meta if s["codec_type"] == "audio"]
    sp.run(
        [ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", str(video), "-f", "null", "-"],
        check=True,
    )
    x, y = sound(wav, ffmpeg), sound(video, ffmpeg)
    bounds = np.linspace(0, len(x), 6, dtype=int)
    checks = [window(x, y, int(lo), int(hi)) for lo, hi in zip(bounds, bounds[1:])]
    with video.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
    errors = []
    if (v["width"], v["height"], v["avg_frame_rate"]) != (1080, 1920, "24/1") or int(
        v["nb_frames"]
    ) != math.ceil(24 * n / sr):
        errors.append("dimensiones, cadencia o fotogramas")
    if (
        abs(float(a["duration"]) - n / sr) > 0.002
        or int(a["channels"]) != ch
        or int(a["sample_rate"]) != sr
    ):
        errors.append("duración o formato del audio")
    if any(abs(float(t["start_time"])) > 0.002 for t in (v, a)):
        errors.append("origen del tiempo")
    if not any(checks) or any(
        w and (abs(w["retardo_ms"]) > 2 or w["correlacion"] < 0.95) for w in checks
    ):
        errors.append("revisar pista, sincronización o señal insuficiente")
    return dict(sha256=digest, streams=meta, ventanas=checks, revisar=errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("wav", type=Path)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    args = parser.parse_args()
    stats = verify(args.video, args.wav, args.ffmpeg, args.ffprobe)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    raise SystemExit(1 if stats["revisar"] else 0)
