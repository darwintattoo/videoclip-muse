"""Efectos de la edición de Pico. La línea de tiempo se recibe desde montar.py."""

import os
import cv2 as cv, numpy as np, math
from functools import lru_cache
from PIL import Image, ImageFont, ImageDraw

cv.setNumThreads(4)
W, H = 1080, 1920
pi = math.pi


def color(s):
    return tuple(bytes.fromhex(s)[::-1])


def clamp(t):
    return min(1, max(0, t))


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def out(t):
    return 1 - (1 - clamp(t)) ** 3


def spring(t):
    return 1 - 2 ** (-8 * max(0, t)) * math.cos(9 * max(0, t)) if t > 0 else 0


def mix(a, b, t):
    return cv.addWeighted(a, 1 - clamp(t), b, clamp(t), 0)


def fit(img, w, h):
    return cv.resize(
        img,
        (int(round(w)), int(round(h))),
        interpolation=cv.INTER_AREA if img.shape[1] > w else cv.INTER_CUBIC,
    )


def solid(c, w=W, h=H):
    a = np.empty((h, w, 3), np.uint8)
    a[:] = c
    return a


def gray(frame):
    return cv.cvtColor(frame, cv.COLOR_BGR2GRAY)


def tight(mask):
    return cv.boundingRect(mask)


def largest(m):
    return max(cv.findContours(m, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0], key=cv.contourArea)


def blur(m, s):
    return (
        cv.GaussianBlur(m, (0, 0), s)
        if s < 4
        else fit(
            cv.GaussianBlur(cv.resize(m, None, fx=0.25, fy=0.25), (0, 0), s / 4),
            m.shape[1],
            m.shape[0],
        )
    )


def maskmix(bg, fg, m):
    if isinstance(fg, tuple):
        fg = solid(fg, bg.shape[1], bg.shape[0])
    if m.ndim == 2:
        m = cv.cvtColor(m, cv.COLOR_GRAY2BGR)
    return cv.add(
        cv.multiply(bg, cv.bitwise_not(m), scale=1 / 255), cv.multiply(fg, m, scale=1 / 255)
    )


def put(bg, obj, x, y, m=None):
    x = round(x)
    y = round(y)
    h, w = obj.shape[:2]
    left = max(x, 0)
    top = max(y, 0)
    right = min(bg.shape[1], x + w)
    bottom = min(bg.shape[0], y + h)
    if left >= right or top >= bottom:
        return
    roi = np.s_[top - y : bottom - y, left - x : right - x]
    dst = bg[top:bottom, left:right]
    dst[:] = obj[roi] if m is None else maskmix(dst, obj[roi], m[roi])


def alpha(f, k):
    base = np.median(f[38:122:6, 40:-40:10], axis=(0, 1))
    # Foreground varies strongly in chromaticity or darkness. Reject shadows on paper.
    d = cv.absdiff(f, tuple(map(float, base)))
    mx = np.maximum.reduce(cv.split(d))
    # discriminate against red paper when reflections hit the fleece
    fg = cv.inRange(mx, 37 if k != 6 else 30, 255)
    fg = cv.morphologyEx(fg, cv.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    hsv = cv.cvtColor(f, cv.COLOR_BGR2HSV)
    ref = cv.cvtColor(np.array([[base]], dtype=np.uint8), cv.COLOR_BGR2HSV)[0, 0].astype(int)
    hue = cv.absdiff(hsv[:, :, 0], int(ref[0]))
    hue = np.minimum(hue, 180 - hue)
    paper = (hue < 10) & (cv.absdiff(hsv[:, :, 1], int(ref[1])) < 44) & (hsv[:, :, 2] > 85)
    if k == 6:
        fg = cv.inRange(mx, 18, 255)
        fg[867:][paper[867:] & (hsv[867:, :, 1] > 92) & (hsv[867:, :, 2] < 235)] = 0
        fg = cv.morphologyEx(fg, cv.MORPH_CLOSE, np.ones((11, 11), np.uint8))
    else:
        fg[paper] = 0
    fg[1030:] = 0
    out = cv.drawContours(np.zeros_like(fg), [largest(fg)], 0, 255, -1)
    if k == 5:
        # keep air visible between headphones and cap
        p = f.astype("int16")
        neg = (p[:, :, 1] - p[:, :, 2] > 25) & (p[:, :, 1] - p[:, :, 0] > 20) & (p[:, :, 1] > 145)
        neg[641:] = False
        out[neg] = 0
    return blur(cv.erode(out, np.ones((3, 3), np.uint8)), 1.12)


def findscreen(f):
    mask = cv.inRange(cv.cvtColor(f, cv.COLOR_BGR2HSV), (17, 135, 118), (38, 255, 255))
    mask[:415] = 0
    mask[933:] = 0
    p = largest(mask)
    x, y, w, h = cv.boundingRect(p)
    return x, y, w, h


class Head:
    def __init__(self, f, k, track=None):
        self.f = f
        self.k = k
        self.track = track
        self.mask = alpha(f, k) if track is None else track[0]
        self.x, self.y, self.w, self.h = cv.boundingRect(cv.inRange(self.mask, 120, 255))
        self.cx = self.x + self.w * 0.5
        self.cy = self.y + self.h * 0.5
        if track is not None:

            def center(b):
                return (b[0] + b[2] / 2, b[1] + b[3] / 2)

            self.eye, self.lip = center(track[1]), center(track[2])
            return
        x, y, w, h = findscreen(f)
        self.screen = (x, y, w, h)
        self.eye = (x + w * 0.5, y + h * (0.25 if k == 2 else 0.34))
        self.lip = (x + w * 0.5, y + h * (0.66 if k == 2 else 0.708))

    def layer(self, sc, cx, cy, flip=False):
        # a constant anchor preserves the generated head motion
        x, y, w, h = self.x, self.y, self.w, self.h
        sl = np.s_[max(0, y - 4) : y + h + 4, max(0, x - 4) : x + w + 4]
        patch = self.f[sl]
        mask = self.mask[sl]
        ox = sl[1].start
        oy = sl[0].start
        if flip:
            patch = cv.flip(patch, 1)
            mask = cv.flip(mask, 1)
            ox = 720 - ox - patch.shape[1]
        ax = round(cx + (ox - 360) * sc)
        ay = round(cy + (oy - 590) * sc)
        ww, hh = round(patch.shape[1] * sc), round(patch.shape[0] * sc)
        return fit(patch, ww, hh), fit(mask, ww, hh), ax, ay


def shadow(o, x, y, w, h, opac=0.4):
    w, h = int(w), int(h)
    dx = np.linspace(-2.6, 2.6, w)
    dy = np.linspace(-2.6, 2.6, h)
    a = (np.exp(-np.add.outer(dy * dy, dx * dx) * 0.68) * 255 * opac).astype(np.uint8)
    put(o, solid((21, 10, 37), w, h), x - w / 2, y - h / 2, a)


def draw(o, a, sc, cx, cy, flip=False, sh=False):
    obj, m, x, y = a.layer(sc, cx, cy, flip)
    if sh:
        shadow(o, cx + 9 * sc, cy + 399 * sc, 644 * sc, 117 * sc, 0.48)
    put(o, obj, x, y, m)


def dot(o, xy, r, c, t=-1):
    cv.circle(o, tuple(map(round, xy)), round(r), c, t, cv.LINE_AA)


def line(o, a, b, c, t=2):
    cv.line(o, tuple(map(round, a)), tuple(map(round, b)), c, t, cv.LINE_AA)


@lru_cache(None)
def font(px, f="consolab"):
    override = os.getenv("MUSE_MONO" if f == "consolab" else "MUSE_SANS")
    fallback = "DejaVuSansMono-Bold.ttf" if f == "consolab" else "DejaVuSans-Bold.ttf"
    choices = [override] if override else ["C:/Windows/Fonts/" + f + ".ttf", fallback]
    for name in choices:
        try:
            return ImageFont.truetype(name, px)
        except OSError:
            pass
    raise ValueError("Indica una fuente válida con MUSE_MONO y MUSE_SANS")


@lru_cache(128)
def glyph(s, px, f="consolab", stroke=0):
    fo = font(px, f)
    x, y, x1, y1 = fo.getbbox(s)
    tmp = Image.new("L", (x1 - x + 4 + stroke * 2, y1 - y + 4 + stroke * 2), 0)
    ImageDraw.Draw(tmp).text(
        (2 - x + stroke, 2 - y + stroke), s, font=fo, fill=255, stroke_width=stroke, stroke_fill=255
    )
    return np.asarray(tmp)


def label(o, s, x, y, c, px=24, box=None, pad=8):
    a = glyph(s, px)
    h, w = a.shape
    if box:
        cv.rectangle(o, (int(x) - pad, int(y) - pad), (int(x) + w + pad, int(y) + h + pad), box, -1)
    put(o, solid(c, w, h), x, y, a)


@lru_cache(30)
def paper(rgb):
    y, x = np.mgrid[-1:1:1920j, -1:1:1080j].astype(np.float32)
    v = 5 - 13 * (0.42 * (x + 0.12) ** 2 + 0.67 * (y + 0.14) ** 2)
    return np.uint8(np.clip(v[:, :, None] + np.array(color(rgb), np.float32), 0, 255))


blue = color("2537ee")
white = color("fffcef")
black = color("0d0c14")


def plate(k):
    return paper(["", "ffa980", "f7a7bd", "b9b9fc", "f4b6b0", "a3e6d4", "ffba7e"][k]).copy()


def mapp(a, xy, sc, cx, cy):
    return (cx + (xy[0] - 360) * sc, cy + (xy[1] - 590) * sc)


def rings(o, a, fr, scale, cx, cy, col=white):
    p = cv.approxPolyDP(largest(cv.inRange(a.mask, 128, 255)), 2, True).reshape(-1, 2)
    for i in range(4):
        t = fr - i * 2
        if t < 0 or t >= 18:
            continue
        j = (0.99 + 0.33 * out(t / 22)) * scale
        linepts = ((p - [360, 590]) * j + [cx, cy]).astype(np.int32)
        k = clamp((18 - t) / 13)
        if k > 0:
            cv.polylines(
                o,
                [linepts],
                True,
                tuple(round(255 * k + (1 - k) * v) for v in o[160, 80]),
                max(1, round(5 * k)),
                cv.LINE_AA,
            )


def hero(a, d, ending=False):
    bg = plate(1)
    s = 1.255 + 0.105 * math.exp(-0.22 * d)
    x = 540
    y = 908 - 25 * math.sin(d * 0.28)
    rings(bg, a, d - (0 if ending else 3), s, x, y)
    draw(bg, a, s, x, y, sh=True)
    return bg


def wall(A, d):
    z = 1 + 4 * (1 - clamp(d / 18)) ** 3
    size = int(round(216 * z / 2)) * 2
    hh = int(round(384 * z / 2)) * 2
    o = solid(black)
    vals = [2, 5, 3, 1, 4, 6, 1, 4, 2, 3, 4, 2, 6, 5, 1, 3, 6, 1, 4, 2, 5, 4, 2, 3, 6]
    for j, k in enumerate(vals):
        if d >= 17:
            k = 1 + (k - 1 + ((d - 17) // 3 + 1) * (1 + j // 5 % 2)) % 6
        x0 = 540 - size // 2 + (j % 5 - 2) * size
        y0 = 960 - hh // 2 + (j // 5 - 2) * hh
        if x0 + size <= 0 or x0 >= W or y0 + hh <= 0 or y0 >= H:
            continue
        pic = fit(
            paper(["", "ffb875", "f7a7bd", "b9b9fc", "f4b6b0", "a3e6d4", "ffba7e"][k]), size, hh
        )
        draw(pic, A[k], 0.284 * z, size / 2, hh * 0.472, sh=True)
        put(o, pic, x0, y0)
    return o


def panel(o, x1, y1, x2, y2, c=white, sz=56, w=5):
    for x, i in [(x1, 1), (x2, -1)]:
        for y, j in [(y1, 1), (y2, -1)]:
            line(o, (x, y), (x + sz * i, y), c, w)
            line(o, (x, y), (x, y + sz * j), c, w)


def hud(a, d):
    o = plate(2)
    sc = 1.305
    x = 540
    y = 896
    draw(o, a, sc, x, y, sh=True)
    ex, ey = mapp(a, a.eye, sc, x, y)
    mx, my = mapp(a, a.lip, sc, x, y)
    r = 396 + round((1 - out(d / 5)) * 90)
    panel(o, ex - r, ey - 416, ex + r, ey + 349, blue, 68, 5)
    label(o, identifier + "_02", ex - r + 12, ey - 461, white, 32, blue)
    # Small tracking points at the temples and along the bridge.
    for dx in (-194, -14, 14, 194):
        dot(o, (ex + dx, ey), 6, white)
    line(o, (ex - 14, ey), (ex + 14, ey), white, 2)
    for i in [-1, 1]:
        line(o, (ex + 194 * i, ey), (ex + 265 * i, ey - 120), white)
        line(o, (ex + 265 * i, ey - 120), (ex + 353 * i, ey - 120), white)
        dot(o, (ex + 353 * i, ey - 120), 6, white)
        line(o, (mx + i * 171, my + 5), (mx + i * 248, my + 110), blue, 3)
        dot(o, (mx + i * 171, my + 5), 7, blue)
    pos = ey - 362 + clamp(d / 14) * 668
    for dx in [-1, 1]:
        line(o, (ex + dx * (r - 35), pos), (ex + dx * (r + 25), pos), blue, 5)
    return o


def boxface(a, d):
    o = paper("ff5618").copy()
    sc = 1.43
    cx = 540
    cy = 905
    img, m, x, y = a.layer(sc, cx, cy)
    put(o, solid((10, 9, 11), img.shape[1], img.shape[0]), x, y, m)
    ex, ey = mapp(a, a.eye, sc, cx, cy)
    mx, my = mapp(a, a.lip, sc, cx, cy)
    ey -= 40
    my += 32
    w = round(216 * clamp((d + 3) / 4))
    v = round(160 * clamp((d + 3) / 4))
    for i in [-1, 1]:
        line(o, (ex + i * w, ey + 61), (mx + i * v, my - 92), white)
        dot(o, (ex + i * w, ey + 61), 5, white)
    for u, j, r, rh, s in [(ex, ey, w, 61, "EYES"), (mx, my, v, 92, "MOUTH")]:
        x0, y0, x1, y1 = round(u - r), round(j - rh), round(u + r), round(j + rh)
        if a.track is not None:
            tx, ty, tw, th = a.track[1 if s == "EYES" else 2]
            patch = a.f[ty : ty + th, tx : tx + tw]
        else:
            sx, sy, sw, sh = a.screen
            if s == "EYES":
                patch = a.f[sy + 48 : sy + 133, sx + 28 : sx + sw - 28]
            else:
                patch = a.f[sy + 132 : sy + 260, sx + 50 : sx + sw - 50]
        put(o, fit(patch, x1 - x0, y1 - y0), x0, y0)
        cv.rectangle(o, (x0, y0), (x1, y1), white, 3, cv.LINE_AA)
        label(o, s, x0 + 5, y0 - 32 if s == "EYES" else y1 + 11, black, 27, white, 5)
    return o


@lru_cache(None)
def alphabet():
    bank = []
    for ch in " .:-=+!iTtXH8M@#":
        z = np.zeros((16, 10), np.uint8)
        g = glyph(ch, 16)
        if ch != " ":
            z[2:15, 0:10] = fit(g, 10, 13)
        bank.append(z)
    return np.stack(bank)


def asciihead(a, d, wipe=True):
    o = plate(a.k)
    sc = 1.37
    cx = 540
    cy = 923
    shadow(o, 540, 1470, 850, 134)
    f, m, x, y = a.layer(sc, cx, cy)
    gr = gray(f)
    h, w = gr.shape
    cw = math.ceil(w / 10)
    ch = math.ceil(h / 16)
    indices = (fit(gr, cw, ch).astype(float) / 256 * 16).astype(int)
    codes = alphabet()[indices].transpose(0, 2, 1, 3).reshape(ch * 16, cw * 10)[:h, :w]
    mat = maskmix(
        cv.convertScaleAbs(f, alpha=0.46),
        cv.addWeighted(f, 0.61, solid(white, w, h), 0.39, 0),
        codes,
    )
    if wipe:
        j = int(h * smooth((d - 8) / 9))
        mat[:j] = f[:j]
        if 2 < j < h - 2:
            mat[j - 3 : j + 3] = white
    put(o, mat, x, y, m)
    if wipe and 2 < j < h - 2:
        line(o, (52, y + j), (1028, y + j), white, 4)
        dot(o, (54, y + j), 8, white)
        dot(o, (1026, y + j), 8, white)
    return o


def typer(a, d):
    o = plate(a.k)
    c = blue
    for i in range(10):
        g = glyph(identifier + "_0" + str(a.k) + "   ", 110, "arialbd")
        fw = g.shape[1]
        p = -fw + (i * 90 + (d * 17 if i % 2 == 0 else -d * 13)) % fw
        y = 298 + i * 126
        alpha = clamp((d - 0.4 * i + 2) / 4)
        while p < W:
            put(
                o,
                solid(c if i in (1, 4, 7, 9) else white, fw, g.shape[0]),
                p,
                y,
                (g * alpha).astype(np.uint8),
            )
            p += fw
    draw(o, a, 1.35 + 0.075 * math.exp(-0.24 * d), 540, 911, sh=True)
    return o


def tone(f, lo, hi, contrast=1):
    x = np.clip((np.arange(256) - 127.5) * contrast + 127.5, 0, 255)[:, None] / 255
    lut = np.uint8(x * np.array(color(hi)) + (1 - x) * np.array(color(lo)))
    return lut[gray(f)]


@lru_cache(None)
def dots():
    y, x = np.indices((1920, 1080), np.float32)
    return ((np.sin(0.37 * (x + y)) + np.cos(0.37 * (x - y))) * 48).astype(np.int16)


def half(a, d):
    o = plate(a.k)
    draw(o, a, 1.4 + 0.055 * math.sin(d * 0.25), 540, 920, sh=True)
    g = gray(o).astype(np.int16)
    z = np.clip((g + dots() - 128) * 4 + 128, 0, 255)
    z = np.uint8(np.clip(g * 0.46 + z * 0.54, 0, 255))
    return tone(cv.cvtColor(z, cv.COLOR_GRAY2BGR), "0f148b", "dadffb", 1.04)


def details(a, d):
    o = plate(3)
    sc = 0.93
    cx = 540
    cy = 921
    draw(o, a, sc, cx, cy, sh=True)
    for j, pt in enumerate([a.eye, a.lip]):
        e = spring((d - j * 2 + 1) / 10)
        if e <= 0:
            continue
        if a.track is not None:
            x, y = pt
            w, h = [v / 2 for v in a.track[j + 1][2:]]
        else:
            x, y, sw, sh = a.screen
            x = x + sw / 2
            y = y + (83 if not j else 182)
            w, h = (143, 42) if not j else (130, 59)
        xx, yy = mapp(a, (x, y), sc, cx, cy)
        a1, b1, a2, b2 = int(x - w), int(y - h), int(x + w), int(y + h)
        patch = a.f[b1:b2, a1:a2]
        rw = round(596 * e)
        rh = round(rw * h / w)
        px, py = int((692 if not j else 397) - rw / 2), int((362 if not j else 1518) - rh / 2)
        cv.rectangle(
            o,
            (int(xx - sc * w), int(yy - sc * h)),
            (int(xx + sc * w), int(yy + sc * h)),
            white,
            2,
            cv.LINE_AA,
        )
        for i in [-1, 1]:
            line(
                o,
                (xx + i * w * sc, yy + (-1 if not j else 1) * h * sc),
                (px + (i + 1) * rw / 2, py + (0 if j else rh)),
                white,
                2,
            )
        if min(rw, rh) > 0:
            put(o, fit(patch, rw, rh), px, py)
            cv.rectangle(o, (px, py), (px + rw, py + rh), white, 5, cv.LINE_AA)
    return o


def duo(A, d):
    o = paper("adbcf6").copy()
    for i, (k, x, y) in enumerate([(3, 328, 645), (4, 753, 1195)]):
        sc = 0.85 + 0.035 * math.cos(d * 0.45 + i * 3)
        dx = round((1 - out((d - i + 1) / 6)) * 580)
        draw(o, A[k], sc, x + (-dx if i == 0 else dx), y, sh=True)
    return o


def trio(A, d):
    bg = paper("ffbd62").copy()
    a = A[1]
    s = 1.22 - 0.24 * out(d / 18)
    rings(bg, a, d, s, 540, 959)
    for k, t, dx in ((2, 3, -1), (4, 10, 1)):
        if d >= t:
            u = spring((d - t + 1) / 11)
            draw(bg, A[k], 0.62 * u, 540 + dx * 296 * u, 928 - 385 * u, sh=False)
    draw(bg, a, s, 540, 956, sh=True)
    return bg


def mirror(a, d):
    o = plate(4)
    s = 1.61 + 0.1 * math.sin(d * 0.23)
    x = 62 + 62 * out(d / 6)
    draw(o, a, s, x, 905, True)
    o[:, 540:] = cv.flip(o[:, :540], 1)
    shadow(o, 540, 1519, 1580, 251, 0.28)
    return o


def shatter(f, d, scale=1):
    rng = np.random.default_rng(840 + d)
    z = f.copy()
    for j in range(13):
        y = int(rng.integers(274, 1530))
        hh = int(rng.integers(12, 114))
        z[y : y + hh] = np.roll(f[y : y + hh], int(rng.integers(-88, 88) * scale), axis=1)
    shift = max(1, round(20 * scale))
    z[:, :, 2] = np.roll(z[:, :, 2], shift, 1)
    z[:, :, 0] = np.roll(z[:, :, 0], -shift, 1)
    return z


def burst(A, d):
    j = min(5, d // 3)
    k = [2, 6, 3, 5, 4, 2][j]
    o = plate(k)
    draw(o, A[k], 1.39 + 0.08 * (d % 3), 540, 908, sh=True)
    palettes = [
        ("ff3931", "0de2de"),
        ("241492", "fff135"),
        ("171121", "ffb487"),
        ("122065", "fc5644"),
        ("5921ce", "ffea35"),
        ("19092f", "fea5ac"),
    ]
    if j in (0, 1, 3, 4):
        h = tone(o, *palettes[j], 1.24)
        v = np.roll(h, (-16 if j == 0 else 16) * (1 + d % 3), 1)
        h[:, :, 2] = v[:, :, 2]
        return h
    return o


# Cutting clock is shared between all six performances.
identifier = "PICO"
cuts = []


def punch(o, d):
    r = [3.48, 2.28, 1.5, 1.19, 1.055, 1.008][d]
    x, y = 540, round(960 + 220 * min(1, (r - 1) * 1.65))
    w, h = round(540 / r), round(960 / r)
    y = min(1920 - h, y)
    patch = fit(o[y - h : y + h, x - w : x + w], 1080, 1920)
    if d < 4:
        for k in [1, 2, 3]:
            border = (4 - d) * k * 2
            patch = mix(patch, fit(patch[border:-border, border:-border], 1080, 1920), 0.22)
    return patch


def single(A, j):
    start, name = next((s, n) for s, n in cuts[::-1] if s <= j)
    d = j - start
    if name == "entrada":
        o = hero(A[1], d)
        if d < 6:
            o = punch(o, d)
    elif name == "hud":
        o = hud(A[2], d)
    elif name == "barrido":
        o = asciihead(A[3], d)
    elif name == "tipo":
        o = typer(A[4], d)
    elif name == "mascara":
        o = boxface(A[1], d)
    elif name == "trama":
        o = half(A[3 if sum(n == "trama" and t <= j for t, n in cuts) > 1 else 5], d)
    elif name == "tintas":
        o = plate(6)
        draw(o, A[6], 1.36, 540, 932, sh=True)
        o = tone(o, "201455", "5af8da", 1.21)
    elif name == "detalle":
        o = details(A[5], d)
    elif name == "duo":
        o = duo(A, d)
    elif name == "pared":
        o = wall(A, d)
    elif name == "trio":
        o = trio(A, d)
    elif name == "ascii":
        o = asciihead(A[2], d, False)
    elif name == "espejo":
        o = mirror(A[4], d)
    elif name == "rafaga":
        o = burst(A, d)
    elif name == "cierre":
        o = hero(A[1], d, True)
        if d < 6:
            o = mix(o, solid(white), [0.95, 0.65, 0.39, 0.21, 0.1, 0.04][d])
    else:
        raise ValueError(name)
    if name in ("tipo", "mascara", "tintas", "ascii") and d < 2:
        o = shatter(o, j, 1 if d == 0 else 0.38)
    if name == "pared" and d < 2:
        o = mix(o, solid(white), 0.64 if d == 0 else 0.20)
    return o


def swipe(before, after, amt, vert):
    axis = 0 if vert else 1
    n = H if vert else W
    z = np.concatenate((before, after), axis=axis)
    a = round(n * amt)
    p = z[a : a + n] if vert else z[:, a : a + n]
    blurpx = max(3, round(85 * math.sin(pi * amt)))
    return cv.blur(p, (1, blurpx) if vert else (blurpx, 1))


needed = {
    "entrada": [1],
    "hud": [2],
    "barrido": [3],
    "tipo": [4],
    "mascara": [1],
    "trama": [3, 5],
    "tintas": [6],
    "detalle": [5],
    "duo": [3, 4],
    "pared": [1, 2, 3, 4, 5, 6],
    "trio": [1, 2, 4],
    "ascii": [2],
    "espejo": [4],
    "rafaga": [2, 6, 3, 5, 4],
    "cierre": [1],
}
