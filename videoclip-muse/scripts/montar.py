"""Montaje local de seis vistas con un reloj común y un WAV maestro."""

import argparse
import hashlib
import json
import math
import subprocess
import tempfile
import wave
from contextlib import ExitStack
from pathlib import Path
import efectos as fx
import cv2 as cv
import numpy as np


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def inputs(cfg, root):
    require(cfg["perfil"] in ("pico", "externo"), "Perfil desconocido")
    require(len(cfg["tomas"]) == 6, "Esta plantilla usa seis vistas")
    audio = root / cfg["audio"]
    sources = [root / x for x in cfg["tomas"]]
    files = [audio, *sources]
    for path in files:
        require(path.is_file(), f"Falta el archivo {path}")
    if "sha256" in cfg:
        require(len(cfg["sha256"]) == len(files), "Se esperan siete hashes")
        for src, expected in zip(files, cfg["sha256"]):
            with src.open("rb") as f:
                require(
                    hashlib.file_digest(f, "sha256").hexdigest() == expected,
                    f"Cambió el original {src}",
                )
    with wave.open(str(audio), "rb") as wav:
        count = math.ceil(24 * wav.getnframes() / wav.getframerate())
    require(count > 0, "WAV vacío")
    cuts = cfg["cortes"]
    require(cuts and cuts[0][0] == 0, "El primer corte debe empezar en 0")
    prev = -1
    for frame, name in cuts:
        require(
            type(frame) is int and prev < frame < count,
            f"Corte fuera de orden o de duración en {frame}",
        )
        require(name in fx.needed, f"Efecto desconocido {name}")
        prev = frame
    swipes = {int(k): v for k, v in cfg.get("barridos", {}).items()}
    for f, direction in swipes.items():
        require(
            f > 0 and f in [c[0] for c in cuts] and direction in ("h", "v"),
            f"Barrido incorrecto {f}",
        )
    fx.identifier = cfg["identificador"]
    require(
        isinstance(fx.identifier, str) and fx.identifier.strip(), "Falta el identificador gráfico"
    )
    fx.cuts = cuts
    return audio, sources, count, swipes


def region(box):
    x, y, w, h = box
    require(
        all(type(i) is int for i in box) and 0 <= x < x + w <= 720 and 0 <= y < y + h <= 1280,
        f"Región inválida {box}",
    )
    return box


def source(stack, path, count, matte=False):
    cap = cv.VideoCapture(str(path))
    stack.callback(cap.release)
    require(cap.isOpened(), f"No se pudo leer {path}")
    require(
        (cap.get(3), cap.get(4)) == (720, 1280) and abs(cap.get(5) - 24) < 0.001,
        f"Normaliza a 720x1280, 24 fps constantes desde el cuadro cero. Archivo {path}",
    )
    require(cap.get(7) >= count, f"{path} no cubre los {count} cuadros")
    return cap


def frames(cfg, base, stack, sources, count, sample):
    caps = {i: source(stack, p, count) for i, p in enumerate(sources, 1)}
    masks, rects = {}, {}
    if cfg["perfil"] == "externo":
        require(len(cfg["seguimiento"]) == 6, "Faltan datos de seguimiento por toma")
        for k, info in enumerate(cfg["seguimiento"], 1):
            masks[k] = source(stack, base / info["mascara"], count, True)
            rects[k] = load(base / info["regiones"])
            require(len(rects[k]) >= count, f"Seguimiento incompleto en vista {k}")
    points = {
        min(count - 1, (a + b) // 2) for (a, _), (b, _) in zip(fx.cuts, fx.cuts[1:] + [[count, ""]])
    }
    for j in range(count):
        for cap in (*caps.values(), *masks.values()):
            require(cap.grab(), f"Decodificación interrumpida en {j}")
        if sample and j not in points:
            continue
        start, name = next((s, n) for s, n in reversed(fx.cuts) if s <= j)
        heads = {}
        for k in fx.needed[name]:
            ok, frame = caps[k].retrieve()
            require(ok, f"No se pudo leer vista {k}, cuadro {j}")
            tr = None
            if k in masks:
                ok, m = masks[k].retrieve()
                require(ok, f"Máscara ilegible en {k}, cuadro {j}")
                mask = fx.gray(m)
                require(
                    0 < np.count_nonzero(mask >= 120) < mask.size,
                    f"Máscara vacía o llena en {k}, cuadro {j}",
                )
                r = rects[k][j]
                tr = (mask, region(r["ojos"]), region(r["boca"]))
            try:
                heads[k] = fx.Head(frame, k, tr)
            except Exception as err:
                raise ValueError(f"Revisar seguimiento de vista {k}, cuadro {j}") from err
        yield j, fx.single(heads, j)


def run(args):
    cfg = load(args.plan)
    root = args.base or args.plan.parent
    audio, sources, count, swipes = inputs(cfg, root)
    target = args.salida
    sample = target.suffix.lower() == ".jpg"
    require(sample or target.suffix.lower() == ".mp4", "Usa .mp4 o .jpg")
    require(not target.exists(), "Elige una salida nueva para conservar el render previo")
    target.parent.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        tmp = (
            Path(stack.enter_context(tempfile.TemporaryDirectory(dir=target.parent))) / target.name
        )
        seq = frames(cfg, root, stack, sources, count, sample)
        if sample:
            cells = []
            for j, image in seq:
                cell = fx.fit(image, 180, 320)
                cv.putText(
                    cell, f"F{j}", (6, 308), cv.FONT_HERSHEY_SIMPLEX, 0.52, (0, 0, 0), 2, cv.LINE_AA
                )
                cells.append(cell)
            while len(cells) % 6:
                cells.append(np.zeros_like(cells[0]))
            sheet = np.vstack([np.hstack(cells[i : i + 6]) for i in range(0, len(cells), 6)])
            require(cv.imwrite(str(tmp), sheet, [cv.IMWRITE_JPEG_QUALITY, 94]), "Falló el contacto")
        else:
            cmd = [
                args.ffmpeg,
                "-v",
                "error",
                "-n",
                "-f",
                "rawvideo",
                "-pixel_format",
                "bgr24",
                "-video_size",
                "1080x1920",
                "-framerate",
                "24",
                "-i",
                "-",
                "-i",
                str(audio),
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-c:v",
                "libx264",
                "-threads",
                "6",
                "-preset",
                "fast",
                "-crf",
                "15",
                "-vf",
                "scale=out_color_matrix=bt709,format=yuv420p",
                "-colorspace",
                "bt709",
                "-color_trc",
                "bt709",
                "-color_primaries",
                "bt709",
                "-c:a",
                "aac",
                "-b:a",
                "288k",
                "-movflags",
                "+faststart",
                str(tmp),
            ]
            with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
                prev = None
                for j, image in seq:
                    if j in swipes:
                        vert = swipes[j] == "v"
                        proc.stdin.write(fx.swipe(prev, image, 0.13, vert).tobytes())
                        prev = fx.swipe(prev, image, 0.71, vert)
                    else:
                        if prev is not None:
                            proc.stdin.write(prev.tobytes())
                        prev = image
                proc.stdin.write(prev.tobytes())
                proc.stdin.close()
                require(proc.wait() == 0, "FFmpeg no terminó")
        require(not target.exists(), "La salida ya existe")
        tmp.rename(target)
    print(target.resolve())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plan", type=Path)
    p.add_argument("--base", type=Path)
    p.add_argument(
        "--salida",
        type=Path,
        required=True,
        help="JPG para la prueba de encuadre o MP4 para el render",
    )
    p.add_argument("--ffmpeg", default="ffmpeg")
    run(p.parse_args())
