from pathlib import Path
import cv2 as cv, numpy as np, subprocess as sp

cv.setNumThreads(3)

import argparse, hashlib


def sha(p):
    # Conserva la comprobación exacta sin publicar el SHA-256 directo del archivo.
    with p.open("rb") as source:
        digest = hashlib.file_digest(source, "sha256").digest()
    return hashlib.sha256(digest).hexdigest()


parser = argparse.ArgumentParser(description="Rehacer el ajuste de la frontal original de Pico")
parser.add_argument("--base", type=Path, required=True)
parser.add_argument("--salida", type=Path, required=True)
parser.add_argument("--ffmpeg", default="ffmpeg")
args = parser.parse_args()
name = args.base / "tomas/01-Muse.mp4"
track = args.base.parent / "Audio-del-reel/Cancion-del-reel.wav"
dst = args.salida
fx = args.ffmpeg
if (
    sha(name) != "8656e14f363bb47a18647dbd6bc579ceebeb4401b65caa8cee0e0722c9951899"
    or sha(track) != "8d0f36ceee75dcf70b1139c51972ed6436b75d77f4630cc2a42a981b196f9b21"
):
    parser.error("Este parche solo corresponde al piloto original y su WAV.")
if dst.suffix.lower() != ".mp4" or dst.exists() or dst.with_suffix(".jpg").exists():
    parser.error("Elige un nombre nuevo .mp4, sin MP4 ni JPG previos")
dst.parent.mkdir(parents=True, exist_ok=True)
# Original beat restarts at 6.857143, both takes have the same mouth shapes.
pairs = {
    0: 158,
    1: 159,
    2: 160,
    311: 310,
    312: 311,
    313: 311,
    314: 312,
    315: 147,
    316: 160,
    317: 152,
    318: 153,
    319: 154,
    320: 155,
    321: 156,
    322: 159,
    323: 160,
}


def matrix(frame):
    mask = cv.inRange(cv.cvtColor(frame, cv.COLOR_BGR2HSV), (17, 135, 130), (38, 255, 255))
    c = max(cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0], key=cv.contourArea)
    p = cv.boxPoints(cv.minAreaRect(c))
    p = np.roll(p, -np.argmin(p.sum(axis=1)), axis=0)
    return cv.getPerspectiveTransform(p, np.float32([[0, 0], [330, 0], [330, 264], [0, 264]]))


def patch(frame, src):
    a = matrix(frame)
    b = matrix(src)
    r = cv.warpPerspective(src, b, (330, 264))
    im = cv.warpPerspective(frame, a, (330, 264))

    def mouth(im):
        mask = cv.inRange(cv.cvtColor(im, cv.COLOR_BGR2GRAY), 0, 110)
        mask[:123] = 0
        mask[242:] = 0
        mask[:, :38] = 0
        mask[:, 292:] = 0
        c = max(
            cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0], key=cv.contourArea
        )
        m = cv.drawContours(np.zeros_like(mask), [c], 0, 255, cv.FILLED)
        return m

    mask = mouth(r) | mouth(im)
    mask = cv.dilate(mask, cv.getStructuringElement(cv.MORPH_ELLIPSE, (13, 13)))
    mask = cv.GaussianBlur(mask, (13, 13), 2)
    # Work in display coordinates, then warp just one time from the same clip
    mat = np.linalg.inv(a)
    shape = (frame.shape[1], frame.shape[0])
    new = cv.warpPerspective(src, mat @ b, shape, flags=cv.INTER_CUBIC)
    alpha = cv.warpPerspective(mask, mat, shape)[..., None].astype(np.float32) / 255
    return np.clip(frame * (1 - alpha) + new * alpha + 0.5, 0, 255).astype("uint8")


cap = cv.VideoCapture(str(name))
src = {}
for j in range(max(pairs.values()) + 1):
    ok, f = cap.read()
    if not ok:
        raise ValueError("Toma incompleta")
    if j in pairs.values():
        src[j] = f
cap.release()
cap = cv.VideoCapture(str(name))
proc = sp.Popen(
    [
        fx,
        "-hide_banner",
        "-v",
        "error",
        "-n",
        "-f",
        "rawvideo",
        "-pixel_format",
        "bgr24",
        "-video_size",
        "720x1280",
        "-framerate",
        "24",
        "-i",
        "-",
        "-i",
        track,
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-c:v",
        "libx264",
        "-threads",
        "6",
        "-crf",
        "14",
        "-preset",
        "fast",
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
        "256k",
        "-movflags",
        "+faststart",
        dst,
    ],
    stdin=sp.PIPE,
)
crops = []
for j in range(328):
    ok, f = cap.read()
    if not ok:
        raise ValueError("Toma incompleta")
    if j in pairs:
        f = patch(f, src[pairs[j]])
    if j in [0, 1, 2, 3, 4] or 310 <= j <= 324:
        crops.append(cv.resize(f[504:916, 138:582], (222, 206), interpolation=cv.INTER_AREA))
    proc.stdin.write(f.tobytes())
cap.release()
proc.stdin.close()
if proc.wait():
    raise RuntimeError("FFmpeg no pudo exportar la frontal")
cv.imwrite(
    str(dst.with_suffix(".jpg")),
    np.vstack([np.hstack(crops[i : i + 5]) for i in range(0, 20, 5)]),
    [cv.IMWRITE_JPEG_QUALITY, 95],
)
