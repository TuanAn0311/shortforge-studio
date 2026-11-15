from __future__ import annotations

import math
import os
import subprocess
import textwrap
from typing import Callable

from PIL import Image, ImageDraw

from core.config import Settings, load_settings
from . import intro, stickfigure
from .stickfigure import FPS, H, W


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


PALETTE = [hex_rgb(c) for c in ("#FFF4E0", "#E6F3FF", "#EAF8E6", "#FCE8F0")]
ACCENT = hex_rgb("#FF5A3C")
WHITE = (255, 255, 255)
CHUNK_WORDS = 3          # số từ mỗi nhóm phụ đề
CAPTION_SIZE = 72
CAPTION_Y = 1500         # dưới chân nhân vật, phía trên vùng giao diện app che
HIP_Y = 950              # nhân vật đặt cao hơn để có chỗ cho đạo cụ và phụ đề
PROP_Y = 330             # đạo cụ nằm phía trên đầu nhân vật
POP_T = 0.12
FLASH_T = 0.14
MOUTH_HZ = 9
SHAKE_T = 0.3
PROGRESS_H = 12
PROP_DELAY = 0.2         # đạo cụ xuất hiện sau khi cảnh bắt đầu
PROP_IN = 0.25


def pick_bg(s, i):
    try:
        return hex_rgb(s["bg"]) if s.get("bg") else PALETTE[i % len(PALETTE)]
    except (ValueError, TypeError):
        return PALETTE[i % len(PALETTE)]


def build_plan(scenes, pad):
    plan, t = [], 0.0
    for i, s in enumerate(scenes):
        d = float(s["duration"])
        words = str(s["voice_text"]).split()
        groups = [" ".join(words[k:k + CHUNK_WORDS])
                  for k in range(0, len(words), CHUNK_WORDS)] or [""]
        speak_end = max(t + 0.05, t + d - pad)
        plan.append({
            "index": i, "start": t, "end": t + d, "speak_end": speak_end,
            "span": max(0.05, (speak_end - t) / len(groups)), "chunks": groups,
            "bg": pick_bg(s, i), "face": s.get("face", "happy"),
            "zoom": s.get("zoom", "in"), "shake": bool(s.get("shake")),
            "prop": s.get("prop"), "sfx": bool(s.get("sfx", True)),
        })
        t += d
    return plan


def scene_at(plan, t):
    for sc in plan:
        if t < sc["end"]:
            return sc
    return plan[-1]


def apply_camera(img, scale, dx=0.0, dy=0.0):
    cw, ch = W / scale, H / scale
    left = min(max((W - cw) / 2 - dx, 0), W - cw)
    top = min(max((H - ch) / 2 - dy, 0), H - ch)
    box = tuple(int(round(v)) for v in (left, top, left + cw, top + ch))
    return img.crop(box).resize((W, H), Image.BILINEAR)


def draw_prop(img, prop, age):
    if not prop or age <= 0:
        return
    e = stickfigure.ease(min(age / PROP_IN, 1.0))
    s = 0.6 + 0.4 * e
    d = ImageDraw.Draw(img)
    cx, cy = W / 2, PROP_Y
    kind, name = prop.get("kind"), prop.get("name")

    if kind == "number" or name == "question":
        label = str(prop.get("text", "")) if kind == "number" else "?"
        font = intro.load_font(int(300 * s))
        bb = d.textbbox((0, 0), label, font=font, stroke_width=10)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        d.text((cx - tw / 2 - bb[0], cy - th / 2 - bb[1]), label, font=font,
               fill=ACCENT, stroke_width=10, stroke_fill=WHITE)
    elif name == "warning":
        r = 160 * s
        d.polygon([(cx, cy - r), (cx - r, cy + r * 0.8), (cx + r, cy + r * 0.8)], fill=ACCENT)
        d.rectangle([cx - r * 0.09, cy - r * 0.4, cx + r * 0.09, cy + r * 0.25], fill=WHITE)
        d.ellipse([cx - r * 0.11, cy + r * 0.38, cx + r * 0.11, cy + r * 0.6], fill=WHITE)
    elif name == "check":
        r = 160 * s
        d.line([(cx - r * 0.6, cy), (cx - r * 0.15, cy + r * 0.45), (cx + r * 0.7, cy - r * 0.5)],
               fill=ACCENT, width=int(60 * s), joint="curve")


def draw_caption(img, sc, t):
    parts = sc["chunks"]
    elapsed = t - sc["start"]
    idx = min(int(elapsed / sc["span"]), len(parts) - 1)
    age = elapsed - idx * sc["span"]
    text = parts[idx]
    if not text:
        return
    scale_e = stickfigure.ease(min(age / POP_T, 1.0))
    font = intro.load_font(int(CAPTION_SIZE * (0.85 + 0.15 * scale_e)))
    d = ImageDraw.Draw(img)
    body = "\n".join(textwrap.wrap(text, 16) or [text])
    bb = d.multiline_textbbox((0, 0), body, font=font, align="center",
                              spacing=8, stroke_width=6)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x = (W - tw) / 2 - bb[0]
    y = CAPTION_Y - th / 2 - bb[1]
    d.multiline_text((x, y), body, font=font, fill=ACCENT, align="center",
                     spacing=8, stroke_width=6, stroke_fill=WHITE)


def draw_progress(img, frac):
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, PROGRESS_H], fill=(230, 230, 230))
    d.rectangle([0, 0, int(W * min(max(frac, 0), 1)), PROGRESS_H], fill=ACCENT)


def compose(plan, timeline, t):
    sc = scene_at(plan, t)
    t_in = t - sc["start"]
    dur = sc["end"] - sc["start"]
    speaking = sc["start"] <= t < sc["speak_end"]
    mouth = 0.5 + 0.5 * math.sin(2 * math.pi * MOUTH_HZ * t) if speaking else 0.0
    pose, offset = stickfigure.pose_at(timeline, t)

    img = stickfigure.draw_frame(pose, offset, hip_screen=(W / 2, HIP_Y),
                                 bg=sc["bg"], mouth=mouth, face=sc["face"])

    prog = t_in / dur if dur > 0 else 0.0
    scale = 1.04 + 0.05 * prog if sc["zoom"] == "in" else 1.09 - 0.05 * prog
    dx = dy = 0.0
    if sc["shake"] and t_in < SHAKE_T:
        a = 14 * (1 - t_in / SHAKE_T)
        dx = a * math.sin(2 * math.pi * 25 * t_in)
        dy = a * math.cos(2 * math.pi * 21 * t_in)
    img = apply_camera(img, scale, dx, dy)

    draw_prop(img, sc["prop"], t_in - PROP_DELAY)
    if speaking:
        draw_caption(img, sc, t)
    draw_progress(img, t / plan[-1]["end"])

    if not sc.get("_shared_transitions") and sc["index"] > 0 and t_in < FLASH_T:
        a = 0.7 * (1 - t_in / FLASH_T)
        img = Image.blend(img, Image.new("RGB", (W, H), WHITE), a)
    return img.tobytes()


def render(
    scenes,
    out_path,
    pad=None,
    on_progress: Callable[[int, int], None] | None = None,
):
    if pad is None:
        pad = load_settings().pad
    timeline = stickfigure.build_timeline(scenes)
    plan = build_plan(scenes, pad)
    frames = int(round(plan[-1]["end"] * FPS))
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "20",
           str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(frames):
        proc.stdin.write(compose(plan, timeline, f / FPS))
        if on_progress and (f % 15 == 0 or f == frames - 1):
            on_progress(f + 1, frames)
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg dựng hình thất bại")
    return plan


def sfx_events(plan, offset, settings: Settings | None = None):
    """Danh sách (đường dẫn, thời điểm tính từ đầu video) cho các hiệu ứng âm thanh."""
    s_cfg = settings or load_settings()
    sfx_dir = str(s_cfg.sfx_path)
    events = []
    for sc in plan:
        if not sc["sfx"]:
            continue
        if sc["index"] > 0:
            events.append(("whoosh", sc["start"]))
        if sc["prop"]:
            events.append(("ding", sc["start"] + PROP_DELAY))
        for k in range(len(sc["chunks"])):
            events.append(("pop", sc["start"] + k * sc["span"]))
    return [(os.path.join(sfx_dir, f"{name}.wav"), t + offset) for name, t in events]
