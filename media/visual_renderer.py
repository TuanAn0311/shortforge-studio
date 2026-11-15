from __future__ import annotations

import math
import os
import re
import subprocess
import textwrap

from PIL import Image, ImageDraw, ImageFilter

from media import emoji_art, theme
from media.stickfigure import FPS, H, W, ease

PAD = 0.4
SFX_DIR = "sfx"
ACCENTS = ["#FFD84D", "#FF5A5F", "#3EE0C4", "#B49CFF", "#FF9F43"]
INK = (14, 14, 14)
EMOJI_BASE = 520
EXTRA_SIZE = 150
POP_T = 0.35
WIPE_T = 0.3
PROGRESS_H = 14
MARGIN = 40  # lề thêm quanh nền để máy quay có chỗ trôi

LAYOUTS = [
    {"emoji_y": 700, "text_y": 1280},   # emoji trên, chữ dưới
    {"emoji_y": 980, "text_y": 560},    # chữ trên, emoji dưới
    {"emoji_y": 820, "text_y": 1340},   # emoji giữa, chữ thấp
]
EXTRA_POS = [(190, 440), (890, 440), (890, 1480)]
NUMBER_RE = re.compile(r"[\d.,%+\-]{1,5}")


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def ease_out_back(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def _chunks(text: str, n: int = 3) -> list[str]:
    words = str(text).split()
    return [" ".join(words[k:k + n]) for k in range(0, len(words), n)] or [""]


# ---------- Cache ảnh (tính một lần, dùng lại nhiều khung) ----------

_glow_cache: dict = {}
_keyword_cache: dict = {}


def _glow(rgb, size):
    key = (rgb, size)
    if key not in _glow_cache:
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        ImageDraw.Draw(img).ellipse(
            [size * 0.15, size * 0.15, size * 0.85, size * 0.85],
            fill=rgb + (110,))
        _glow_cache[key] = img.filter(ImageFilter.GaussianBlur(size * 0.12))
    return _glow_cache[key]


def _keyword_image(text: str, size: int, accent, style: str) -> Image.Image:
    """style: 'pill' (khung màu đặc), 'outline' (chữ viền), 'number' (số lớn)."""
    key = (text, size, accent, style)
    if key in _keyword_cache:
        return _keyword_cache[key]

    font = theme.pixel_font(size)
    wrap = max(6, int(900 / (size * 0.68)))
    body = "\n".join(textwrap.wrap(text, wrap) or [text])
    probe = ImageDraw.Draw(Image.new("RGB", (4, 4)))
    bb = probe.multiline_textbbox((0, 0), body, font=font, align="center", spacing=10)
    tw, th = math.ceil(bb[2] - bb[0]), math.ceil(bb[3] - bb[1])

    px, py, m = 44, 26, 18
    w, h = tw + 2 * px, th + 2 * py
    img = Image.new("RGBA", (w + 2 * m, h + 2 * m), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    tx, ty = m + px - bb[0], m + py - bb[1]

    if style == "pill":
        d.rounded_rectangle([m + 8, m + 8, m + w + 8, m + h + 8], radius=30, fill=(0, 0, 0, 170))
        d.rounded_rectangle([m, m, m + w, m + h], radius=30, fill=accent + (255,))
        d.multiline_text((tx, ty), body, font=font, fill=INK + (255,),
                         align="center", spacing=10)
    else:
        sw = 10 if style == "outline" else 14
        d.multiline_text((tx, ty), body, font=font, fill=accent + (255,),
                         align="center", spacing=10,
                         stroke_width=sw, stroke_fill=INK + (255,))

    _keyword_cache[key] = img
    return img


def _make_base(work: str) -> Image.Image:
    """Nền đã có họa tiết và vignette, rộng hơn khung để máy quay trôi."""
    size = (W + 2 * MARGIN, H + 2 * MARGIN)
    bg = theme.background(work).convert("RGBA")
    canvas = Image.new("RGBA", size, theme.BG + (255,))
    canvas.paste(bg, (MARGIN, MARGIN))

    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).ellipse(
        [-W * 0.15, -H * 0.12, W * 1.15, H * 1.12], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(160))
    shade = mask.point(lambda v: int((255 - v) * 0.7))
    dark = Image.new("RGBA", size, (0, 0, 0, 255))
    dark.putalpha(shade)
    return Image.alpha_composite(canvas, dark)


def _paste_emoji(img, ch, cx, cy, size, angle=0.0):
    em = emoji_art.get(ch, size)
    if em is None:
        return
    if abs(angle) > 0.5:
        em = em.rotate(angle, resample=Image.BICUBIC, expand=True)
    img.paste(em, (int(cx - em.width / 2), int(cy - em.height / 2)), em)


# ---------- Lập kế hoạch và dựng khung ----------

def build_plan(scenes, pad=PAD):
    plan, t = [], 0.0
    for i, s in enumerate(scenes):
        d = float(s["duration"])
        speak_end = t + d - pad
        visual = s.get("visual") or {}
        words = [str(k).strip() for k in (s.get("keywords") or []) if str(k).strip()]
        words = words or _chunks(s["voice_text"])
        plan.append({
            "index": i,
            "start": t,
            "end": t + d,
            "speak_end": speak_end,
            "span": max(speak_end - t, 0.1) / len(words),
            "words": words,
            "emoji": visual.get("emoji"),
            "extra": [e for e in (visual.get("extra") or []) if e][:3],
            "accent": hex_rgb(ACCENTS[i % len(ACCENTS)]),
            "layout": i % len(LAYOUTS),
            "sfx": bool(s.get("sfx", True)),
        })
        t += d
    return plan


def scene_at(plan, t):
    for sc in plan:
        if t < sc["end"]:
            return sc
    return plan[-1]


def compose(plan, base, t: float) -> bytes:
    sc = scene_at(plan, t)
    t_in = t - sc["start"]
    dur = sc["end"] - sc["start"]
    accent = sc["accent"]
    lay = LAYOUTS[sc["layout"]]

    # 1. Máy quay: đẩy chậm và trôi nhẹ
    prog = min(max(t_in / dur, 0.0), 1.0)
    scale = 1.0 + 0.06 * prog
    cw, ch = W / scale, H / scale
    cx = base.width / 2 + 14 * math.sin(2 * math.pi * 0.12 * t)
    cy = base.height / 2 + 10 * math.cos(2 * math.pi * 0.10 * t)
    box = (int(cx - cw / 2), int(cy - ch / 2), int(cx + cw / 2), int(cy + ch / 2))
    img = base.crop(box).resize((W, H), Image.BILINEAR)

    # 2. Dải màu quét khi bắt đầu cảnh
    if not sc.get("_shared_transitions") and t_in < WIPE_T:
        p = t_in / WIPE_T
        x0 = -W * 0.6 + p * (W * 1.6)
        ImageDraw.Draw(img).rectangle([x0, 0, x0 + W * 0.6, H], fill=accent + (255,))

    # 3. Quầng sáng đập nhịp phía sau emoji
    if sc["emoji"]:
        gsize = int(760 * (1 + 0.04 * math.sin(2 * math.pi * 1.2 * t)))
        g = _glow(accent, 760).resize((gsize, gsize), Image.BILINEAR)
        img.paste(g, (int(W / 2 - gsize / 2), int(lay["emoji_y"] - gsize / 2)), g)

    # 4. Emoji chính: nảy ra, lắc nhẹ, lơ lửng
    if sc["emoji"] and t_in >= 0:
        k = ease_out_back(t_in / POP_T)
        size = max(8, int(EMOJI_BASE * max(k, 0.02)))
        bob = 14 * math.sin(2 * math.pi * 0.7 * t)
        angle = 6 * math.sin(2 * math.pi * 0.6 * t)
        _paste_emoji(img, sc["emoji"], W / 2, lay["emoji_y"] + bob, size, angle)

    # 5. Emoji phụ ở góc, lần lượt nhảy vào
    for j, extra in enumerate(sc["extra"]):
        start_e = POP_T + 0.25 + j * 0.2
        if t_in >= start_e:
            k = ease_out_back((t_in - start_e) / POP_T)
            size = max(8, int(EXTRA_SIZE * max(k, 0.02)))
            px, py = EXTRA_POS[j % len(EXTRA_POS)]
            _paste_emoji(img, extra, px, py + 8 * math.sin(2 * math.pi * 0.9 * t + j),
                         size, 0)

    # 6. Từ khóa: đổi theo nhịp lời nói
    words = sc["words"]
    if words:
        elapsed = t - sc["start"]
        idx = min(int(elapsed / sc["span"]), len(words) - 1)
        age = elapsed - idx * sc["span"]
        raw = words[idx]
        text = raw.upper()

        if NUMBER_RE.fullmatch(raw.strip()):
            kimg = _keyword_image(text, 260, accent, "number")
            direction = 0
        elif idx % 2 == 0:
            kimg = _keyword_image(text, 96, accent, "pill")
            direction = 1
        else:
            kimg = _keyword_image(text, 120, accent, "outline")
            direction = -1

        e_in = ease(min(age / 0.25, 1.0))
        slide = direction * (1 - e_in) * W * 0.45
        punch = 0.9 + 0.1 * ease_out_back(age / 0.3)
        if abs(punch - 1) > 0.005:
            kimg = kimg.resize((max(1, int(kimg.width * punch)),
                                max(1, int(kimg.height * punch))), Image.BICUBIC)
        x = int(W / 2 - kimg.width / 2 + slide)
        y = int(lay["text_y"] - kimg.height / 2)
        img.paste(kimg, (x, y), kimg)

    # 7. Thanh tiến trình
    d = ImageDraw.Draw(img)
    frac = min(max(t / plan[-1]["end"], 0.0), 1.0)
    d.rectangle([0, 0, W, PROGRESS_H], fill=(40, 40, 40, 255))
    d.rectangle([0, 0, int(W * frac), PROGRESS_H], fill=accent + (255,))

    return img.convert("RGB").tobytes()


def render(scenes, out_path, pad=PAD, work="work", on_progress=None):
    plan = build_plan(scenes, pad)
    base = _make_base(work)
    total = plan[-1]["end"]
    frames = int(round(total * FPS))

    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "20",
           out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(frames):
        proc.stdin.write(compose(plan, base, f / FPS))
        if on_progress and f % 15 == 0:
            on_progress(f + 1, frames)
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg dựng hình thất bại")
    return plan


def sfx_events(plan, offset, settings=None):
    sfx_dir = settings.sfx_path if settings else SFX_DIR
    ev = []
    for sc in plan:
        if not sc["sfx"]:
            continue
        if sc["index"] > 0:
            ev.append(("whoosh", sc["start"]))
        if sc["emoji"]:
            ev.append(("ding", sc["start"]))
        for j in range(len(sc["extra"])):
            ev.append(("pop", sc["start"] + POP_T + 0.25 + j * 0.2))
        for k in range(len(sc["words"])):
            ev.append(("pop", sc["start"] + k * sc["span"]))
    out = []
    for name, t in ev:
        path = os.path.join(sfx_dir, f"{name}.wav")
        if os.path.exists(path):
            out.append((path, t + offset))
    return out
