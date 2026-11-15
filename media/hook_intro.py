from __future__ import annotations

import math
import os
import subprocess

from PIL import Image, ImageDraw

from media import cream_renderer as cr
from media import emoji_art
from media.stickfigure import FPS, H, W

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SFX_DIR = os.path.join(ROOT, "sfx")

BG_A = (255, 222, 89)
BG_B = (255, 204, 51)
INK = (14, 14, 14)
RED = (255, 90, 95)
WHITE = (255, 255, 255)

CENTER_Y = 820
TEXT_MAX_W = 940
TEXT_MAX_H = 620
LINE_GAP = 20
SLAM_T = [0.05, 0.25, 0.45, 0.65]   # thời điểm từng dòng chữ đập vào
MASCOT_T = 0.5
EMOJI_T = [0.6, 0.8]
EMOJI_SPOTS = [(190, 330), (890, 330)]
FADE_T = 0.3


def _fit(text: str):
    """Chọn cỡ chữ lớn nhất để tiêu đề vừa khung hình."""
    for size in range(170, 79, -10):
        font = cr.ui_font(size)
        lines = cr.wrap_px(text.upper(), font, TEXT_MAX_W)
        if len(lines) * size * 1.1 <= TEXT_MAX_H and all(font.getlength(l) <= TEXT_MAX_W for l in lines):
            return font, lines
    font = cr.ui_font(80)
    return font, cr.wrap_px(text.upper(), font, TEXT_MAX_W)


def _line_image(text, font, fill):
    l, t, r, b = font.getbbox(text)
    pad = 30
    w, h = math.ceil(r - l) + 2 * pad, math.ceil(b - t) + 2 * pad
    img = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x, y = pad - l, pad - t
    # bóng cứng lệch xuống dưới để chữ nổi trên nền vàng
    d.text((x + 10, y + 12), text, font=font, fill=(0, 0, 0, 255),
           stroke_width=12, stroke_fill=(0, 0, 0, 255))
    d.text((x, y), text, font=font, fill=fill + (255,),
           stroke_width=12, stroke_fill=WHITE + (255,))
    return img


def _sunburst(img, t):
    d = ImageDraw.Draw(img)
    cx, cy = W / 2, CENTER_Y
    n, R = 28, 2600
    base = t * 0.6
    for i in range(n):
        a0 = base + 2 * math.pi * i / n
        a1 = a0 + math.pi / n
        color = BG_A if i % 2 == 0 else BG_B
        d.polygon([(cx, cy),
                   (cx + R * math.cos(a0), cy + R * math.sin(a0)),
                   (cx + R * math.cos(a1), cy + R * math.sin(a1))], fill=color)


def _emojis(img, t, chars):
    for i, ch in enumerate(chars[:2]):
        start = EMOJI_T[i]
        if t < start:
            continue
        k = cr.ease_out_back((t - start) / 0.35)
        size = max(8, int(230 * max(k, 0.02)))
        em = emoji_art.get(ch, size)
        if em is None:
            continue
        cx, cy = EMOJI_SPOTS[i]
        bob = 12 * math.sin(2 * math.pi * 1.2 * t + i)
        img.paste(em, (int(cx - em.width / 2), int(cy - em.height / 2 + bob)), em)


def _title(img, t, ctx):
    for i, im in enumerate(ctx["imgs"]):
        age = t - ctx["starts"][i]
        if age < 0:
            continue
        k = cr.ease_out_back(age / 0.3)
        scale = 1 + 1.4 * (1 - k)
        angle = (-4 if i % 2 == 0 else 4) * min(max(age / 0.3, 0.0), 1.0)
        li = im.rotate(angle, resample=Image.BICUBIC, expand=True) if abs(angle) > 0.1 else im
        if abs(scale - 1) > 0.01:
            if scale <= 0.05:
                continue
            li = li.resize((max(1, int(li.width * scale)), max(1, int(li.height * scale))),
                           Image.BICUBIC)
        img.paste(li, (int(W / 2 - li.width / 2), int(ctx["cy"][i] - li.height / 2)), li)

    bar_t = ctx["starts"][-1] + 0.25
    if t > bar_t:
        p = min(1.0, (t - bar_t) / 0.3)
        d = ImageDraw.Draw(img)
        d.rectangle([W / 2 - 380 * p, ctx["bar_y"], W / 2 + 380 * p, ctx["bar_y"] + 14], fill=INK)


def _mascot(img, t, ctx):
    if t < MASCOT_T or ctx["mascot"] is None:
        return
    m = ctx["mascot"]
    k = cr.ease_out_back((t - MASCOT_T) / 0.45)
    scale = max(k, 0.02)
    mw, mh = max(1, int(m.width * scale)), max(1, int(m.height * scale))
    m2 = m.resize((mw, mh), Image.BICUBIC)
    slide = (1 - min(k, 1.0)) * 400
    bob = 8 * math.sin(2 * math.pi * 0.9 * t)
    y = int(H - mh - 40 + slide + bob)
    img.paste(m2, (int(W / 2 - mw / 2), y), m2)


def _shake(t):
    dx = dy = 0.0
    for ts in SLAM_T:
        age = t - ts
        if 0 <= age < 0.22:
            a = 22 * (1 - age / 0.22)
            dx += a * math.sin(2 * math.pi * 30 * age)
            dy += a * math.cos(2 * math.pi * 26 * age)
    return dx, dy


def _frame(t, duration, ctx) -> bytes:
    img = Image.new("RGB", (W, H), BG_B)
    _sunburst(img, t)
    _emojis(img, t, ctx["emojis"])
    _title(img, t, ctx)
    _mascot(img, t, ctx)

    dx, dy = _shake(t)
    if abs(dx) > 0.5 or abs(dy) > 0.5:
        img = img.transform((W, H), Image.Transform.AFFINE, (1, 0, dx, 0, 1, dy),
                            resample=Image.BILINEAR, fillcolor=BG_B)

    if t < 0.08:
        a = 0.75 * (1 - t / 0.08)
        img = Image.blend(img, Image.new("RGB", (W, H), WHITE), a)

    fade_start = duration - FADE_T
    if t > fade_start:
        a = min(1.0, (t - fade_start) / FADE_T)
        img = Image.blend(img, Image.new("RGB", (W, H), cr.CREAM), a)
    return img.tobytes()


def render(text: str, path: str, duration: float = 2.5,
           emojis: list[str] | None = None, pose: str = "react_surprised",
           mascot: str = "cu-thong-minh") -> str:
    duration = max(float(duration or 0), 1.0 / FPS)
    font, lines = _fit(text)
    if not lines:
        lines = [""]
    n = len(lines)
    imgs = [_line_image(l, font, RED if (i == n - 1 and n > 1) else INK)
            for i, l in enumerate(lines)]

    total_h = sum(im.height for im in imgs) - LINE_GAP * (n - 1)
    y = CENTER_Y - total_h / 2
    cys = []
    for im in imgs:
        cys.append(y + im.height / 2)
        y += im.height - LINE_GAP
    bar_y = int(y + 10)

    starts = [SLAM_T[i] if i < len(SLAM_T) else SLAM_T[-1] + 0.2 * (i - len(SLAM_T) + 1)
              for i in range(n)]

    ctx = {
        "imgs": imgs, "cy": cys, "starts": starts, "bar_y": bar_y,
        "emojis": emojis or [], "mascot": None if mascot in ("none", "off") else cr.mascot_image(pose, mascot),
    }

    frames = max(1, int(round(duration * FPS)))
    raw = path + ".raw.mp4"
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "18",
           raw]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in range(frames):
            proc.stdin.write(_frame(f / FPS, duration, ctx))
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg dựng intro hook thất bại")

        subprocess.run(
            ["ffmpeg", "-y", "-i", raw, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
             "-t", f"{duration:.3f}", "-shortest", "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", path],
            check=True, capture_output=True)
    finally:
        if os.path.exists(raw):
            try:
                os.remove(raw)
            except OSError:
                pass
    return path


def sfx_events(settings=None):
    """Âm thanh cho intro, tính từ đầu video (offset = 0)."""
    sfx_dir = settings.sfx_path if settings else SFX_DIR
    events = [("whoosh", 0.0)] + [("pop", t) for t in SLAM_T] + [("ding", MASCOT_T)]
    out = []
    for name, t in events:
        p = os.path.join(sfx_dir, f"{name}.wav")
        if os.path.exists(p):
            out.append((p, t))
    return out
