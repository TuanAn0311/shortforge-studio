from __future__ import annotations

import math
import os
import random
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from media import emoji_art
from media.stickfigure import FPS, H, W, ease

PAD = 0.4
SFX_DIR = "sfx"
_ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MASCOT_DIR = os.path.join(_ROOT_DIR, "assets", "mascots", "cu-thong-minh", "poses_norm")

CREAM = (245, 231, 211)
GROUND_TOP = (208, 172, 130)
GROUND_BOT = (150, 116, 80)
HORIZON = 1390
INK = (34, 28, 22)
MUTED = (125, 104, 86)
WHITE = (255, 255, 255)
ORANGE = (236, 112, 46)
GREEN = (46, 150, 86)
GOLD = (255, 214, 64)
PILL_STYLES = [((214, 242, 226), (30, 110, 64)), ((250, 224, 214), (150, 60, 30))]

SUB_SIZE = 66
SUB_Y = 1500
SUB_MAX_CHARS = 20
EMOJI_SIZE = 520
POP_T = 0.35
PROGRESS_H = 8
CARD_W = 900
CARD_PAD = 44

FONT_PATHS = [
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

_fonts: dict[int, ImageFont.FreeTypeFont] = {}
_bg = None
_mascots: dict = {}
_pills: dict = {}
_cards: dict = {}
_folders: dict = {}


def ui_font(size: int):
    if size not in _fonts:
        for p in FONT_PATHS:
            try:
                _fonts[size] = ImageFont.truetype(p, size)
                break
            except OSError:
                continue
        else:
            raise RuntimeError("Không tìm thấy font (segoeuib, arialbd hoặc DejaVuSans-Bold)")
    return _fonts[size]


def ease_out_back(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def _norm(s) -> str:
    return "".join(c for c in str(s).lower() if c.isalnum())


def wrap_px(text: str, font, max_w: int) -> list[str]:
    lines, cur = [], ""
    for w in str(text).split():
        trial = (cur + " " + w).strip()
        if not cur or font.getlength(trial) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


ALL_LAYOUTS = (
    "card", "pills", "icons", "figure",
    "bignum", "bars", "steps", "compare", "checklist", "quote",
    "timeline", "ranking", "progress", "grid", "versus",
    "myth", "question", "bubble", "highlight",
    "cycle", "stack", "calendar", "typewriter", "chapter",
)

_HANDLERS: dict | None = None


def _get_handlers() -> dict:
    global _HANDLERS
    if _HANDLERS is None:
        from media import cream_layouts as cl
        from media import cream_layouts_ext as ext
        from media import cream_layouts_v2 as v2
        _HANDLERS = {**cl.HANDLERS, **ext.NEW_HANDLERS, **v2.HANDLERS}
    return _HANDLERS


def _layout(s: dict) -> str:
    if s.get("layout") in ALL_LAYOUTS:
        return s["layout"]
    if s.get("card"):
        return "card"
    if s.get("pills"):
        return "pills"
    if s.get("icons") or s.get("right_label"):
        return "icons"
    for k in ("big", "bars", "steps", "checks", "quote"):
        if s.get(k):
            return {"big": "bignum", "checks": "checklist"}.get(k, k)
    return "figure"


def _even_timings(words, start, speak_end):
    if not words:
        return []
    span = max(speak_end - start, 0.1) / len(words)
    return [(w, start + i * span, start + (i + 1) * span) for i, w in enumerate(words)]


def _group_lines(wt, max_chars: int = SUB_MAX_CHARS):
    lines, cur, length = [], [], 0
    for i, (txt, _, _) in enumerate(wt):
        add = len(txt) + (1 if cur else 0)
        if cur and length + add > max_chars:
            lines.append(cur)
            cur, length, add = [], 0, len(txt)
        cur.append(i)
        length += add
    if cur:
        lines.append(cur)
    return lines


def build_plan(scenes, pad: float = PAD):
    from media.speech_text import visible_text, visible_words
    plan, t = [], 0.0
    for i, s in enumerate(scenes):
        d = float(s["duration"])
        speak_end = t + d - pad
        raw = visible_words(s.get("_words") or [])
        if raw:
            wt = [(str(w["text"]), t + float(w["start"]), t + float(w["start"]) + float(w["dur"]))
                  for w in raw]
        else:
            wt = _even_timings(visible_text(s["voice_text"]).split(), t, speak_end)
        plan.append({
            "index": i,
            "start": t,
            "end": t + d,
            "speak_end": speak_end,
            "wt": wt,
            "sub_lines": _group_lines(wt),
            "layout": _layout(s),
            "data": s,
            "tag": s.get("tag"),
            "emoji": (s.get("visual") or {}).get("emoji"),
            "mascot": s.get("mascot", "cu-thong-minh"),
            "mascot_pose": s.get("mascot_pose") or "talk_normal",
            "emphasis": {_norm(x) for x in s.get("emphasis", [])},
            "brands": {_norm(x) for x in s.get("brands", [])},
            "sfx": bool(s.get("sfx", True)),
        })
        t += d
    return plan


def scene_at(plan, t: float):
    for sc in plan:
        if t < sc["end"]:
            return sc
    return plan[-1]


def background() -> Image.Image:
    global _bg
    if _bg is None:
        img = Image.new("RGB", (W, H), CREAM)
        d = ImageDraw.Draw(img)
        span = H - HORIZON
        for y in range(HORIZON, H):
            k = (y - HORIZON) / span
            c = tuple(int(GROUND_TOP[i] + (GROUND_BOT[i] - GROUND_TOP[i]) * k) for i in range(3))
            d.line([(0, y), (W, y)], fill=c)
        d.line([(0, HORIZON - 4), (W, HORIZON - 4)], fill=(226, 202, 168), width=8)
        _bg = img
    return _bg.copy()


def mascot_image(name: str, mascot: str = "cu-thong-minh"):
    from media.mascots import resolve_pose, safe_name
    safe_name(name)
    key = name if mascot == "cu-thong-minh" else (mascot, name)
    path = os.path.join(MASCOT_DIR, f"{name}.png") if mascot == "cu-thong-minh" else resolve_pose(mascot, name)
    if mascot == "cu-thong-minh" and not os.path.isfile(path):
        path = resolve_pose(mascot, name)
    if path and os.path.isfile(path):
        stamp = os.stat(path).st_mtime_ns
        if _mascots.get(("stamp", key)) != stamp:
            with Image.open(path) as source:
                loaded = source.convert("RGBA")
            if mascot != "cu-thong-minh":
                loaded.thumbnail((600, 540), Image.Resampling.LANCZOS)
            _mascots[key] = loaded
            _mascots[("stamp", key)] = stamp
        return _mascots[key]
    return None


def _pill(text: str, bg, fg, size: int = 48) -> Image.Image:
    key = (text, bg, fg, size)
    if key not in _pills:
        font = ui_font(size)
        l, t, r, b = font.getbbox(text)
        px, py = int(size * 0.8), int(size * 0.42)
        w, h = (r - l) + 2 * px, (b - t) + 2 * py
        img = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([8, 14, 8 + w, 14 + h], radius=h // 2, fill=(60, 40, 20, 70))
        d.rounded_rectangle([0, 0, w, h], radius=h // 2, fill=bg + (255,),
                            outline=WHITE + (255,), width=4)
        d.text((w / 2, h / 2), text, font=font, fill=fg + (255,), anchor="mm")
        _pills[key] = img
    return _pills[key]


def _card_image(card: dict):
    key = (card.get("author", ""), card.get("handle", ""), card.get("text", ""),
           card.get("highlight", ""), card.get("footer", ""))
    if key in _cards:
        return _cards[key]

    f_name, f_handle, f_body, f_foot = ui_font(40), ui_font(30), ui_font(44), ui_font(28)
    lines = wrap_px(card.get("text", ""), f_body, CARD_W - 2 * CARD_PAD)
    line_h, body_top = 66, 150
    foot_top = body_top + len(lines) * line_h + 20
    h = foot_top + 64
    ox = oy = 20

    img = Image.new("RGBA", (CARD_W + 2 * ox, h + 2 * oy + 20), (0, 0, 0, 0))
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [ox + 8, oy + 16, ox + CARD_W + 8, oy + h + 16], radius=36, fill=(90, 60, 30, 90))
    img = Image.alpha_composite(img, shadow.filter(ImageFilter.GaussianBlur(14)))

    d = ImageDraw.Draw(img)
    d.rounded_rectangle([ox, oy, ox + CARD_W, oy + h], radius=36,
                        fill=WHITE + (255,), outline=(230, 220, 205, 255), width=2)
    ax, ay = ox + CARD_PAD, oy + CARD_PAD
    d.ellipse([ax, ay, ax + 76, ay + 76], fill=ORANGE + (255,))
    d.text((ax + 38, ay + 38), (card.get("author", "?")[:1] or "?").upper(),
           font=f_name, fill=WHITE + (255,), anchor="mm")
    d.text((ax + 96, ay + 4), card.get("author", ""), font=f_name, fill=INK + (255,))
    d.text((ax + 96, ay + 48), card.get("handle", ""), font=f_handle, fill=MUTED + (255,))

    hl = card.get("highlight", "")
    hl_box = None
    for li, line in enumerate(lines):
        y = oy + body_top + li * line_h
        d.text((ox + CARD_PAD, y), line, font=f_body, fill=INK + (255,))
        if hl and hl_box is None:
            k = line.find(hl)
            if k >= 0:
                x0 = ox + CARD_PAD + f_body.getlength(line[:k]) - 8
                x1 = ox + CARD_PAD + f_body.getlength(line[:k + len(hl)]) + 8
                hl_box = (x0, y - 8, x1, y + line_h - 12)

    d.text((ox + CARD_PAD, oy + foot_top), card.get("footer", ""),
           font=f_foot, fill=MUTED + (255,))
    _cards[key] = (img, hl_box)
    return _cards[key]


def _folder(label: str) -> Image.Image:
    if label not in _folders:
        fill = (240, 190, 70, 255)
        img = Image.new("RGBA", (360, 280), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 50, 360, 270], radius=26, fill=fill, outline=INK + (255,), width=6)
        d.rounded_rectangle([0, 14, 160, 80], radius=18, fill=fill, outline=INK + (255,), width=6)
        d.rectangle([8, 56, 352, 74], fill=fill)
        d.text((180, 170), label, font=ui_font(56), fill=INK + (255,), anchor="mm")
        _folders[label] = img
    return _folders[label]


def _star(d, cx, cy, r, fill):
    pts = []
    for k in range(8):
        ang = math.pi * k / 4 - math.pi / 2
        rad = r if k % 2 == 0 else r * 0.28
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    d.polygon(pts, fill=fill)


def _paste_emoji(img, ch, cx, cy, size, angle: float = 0.0):
    em = emoji_art.get(ch, max(8, int(size)))
    if em is None:
        return
    if abs(angle) > 0.5:
        em = em.rotate(angle, resample=Image.BICUBIC, expand=True)
    img.paste(em, (int(cx - em.width / 2), int(cy - em.height / 2)), em)


def _draw_tag(img, text: str):
    ImageDraw.Draw(img).text((80, 150), text, font=ui_font(34), fill=MUTED)


def _draw_card_scene(img, sc, t_in: float):
    data = sc["data"]
    cimg, hl_box = _card_image(data.get("card") or {})
    drop = (1 - ease(min(max(t_in / 0.4, 0.0), 1.0))) * 80
    cx = int(W / 2 - cimg.width / 2)
    cy = int(560 - cimg.height / 2 + drop)

    layer = cimg.copy()
    if hl_box:
        p = ease(min(max((t_in - 0.6) / 0.4, 0.0), 1.0))
        if p > 0:
            x0, y0, x1, y1 = hl_box
            ImageDraw.Draw(layer).rounded_rectangle(
                [x0, y0, x0 + (x1 - x0) * p, y1], radius=10,
                outline=ORANGE + (255,), width=5)
    img.paste(layer, (cx, cy), layer)

    date = data.get("date")
    if date:
        tag = _pill(date, ORANGE, WHITE, size=36)
        img.paste(tag, (cx + 20, cy - tag.height + 30), tag)


def _draw_pills_scene(img, sc, t_in: float):
    items = sc["data"].get("pills") or []
    n = len(items)
    if n == 0:
        return
    if n == 2:
        centers = [(W * 0.3, 760), (W * 0.7, 760)]
    else:
        centers = [(W / 2, 640 + i * 190) for i in range(n)]

    for i, text in enumerate(items):
        k = ease_out_back((t_in - i * 0.25) / 0.35)
        if k <= 0.01:
            continue
        bg, fg = PILL_STYLES[i % len(PILL_STYLES)]
        p = _pill(text, bg, fg, size=48)
        w, h = max(1, int(p.width * k)), max(1, int(p.height * k))
        p = p.resize((w, h), Image.BICUBIC)
        cx, cy = centers[i]
        img.paste(p, (int(cx - w / 2), int(cy - h / 2)), p)

    rnd = random.Random(sc["index"] * 131 + 7)
    d = ImageDraw.Draw(img)
    for _ in range(10):
        start = 0.5 + rnd.random() * 1.2
        sx = rnd.uniform(W * 0.2, W * 0.8)
        sy = rnd.uniform(580, 900)
        age = t_in - start
        if 0 <= age < 0.8:
            _star(d, sx, sy, 22 * math.sin(math.pi * age / 0.8), (255, 200, 70))


def _draw_icons_scene(img, sc, t_in: float):
    data = sc["data"]
    left = data.get("left")
    if left:
        k = max(ease_out_back(t_in / POP_T), 0.02)
        _paste_emoji(img, left, 300, 780, 360 * k)

    p = ease(min(max((t_in - 0.4) / 0.4, 0.0), 1.0))
    if p > 0:
        d = ImageDraw.Draw(img)
        x0, x1, y = 470, 640, 780
        d.line([(x0, y), (x0 + (x1 - x0) * p, y)], fill=ORANGE, width=12)
        if p > 0.95:
            d.polygon([(x1, y), (x1 - 30, y - 22), (x1 - 30, y + 22)], fill=ORANGE)

    label = data.get("right_label")
    if label:
        k = ease_out_back((t_in - 0.6) / POP_T)
        if k > 0.01:
            fo = _folder(label)
            w, h = max(1, int(fo.width * k)), max(1, int(fo.height * k))
            fo = fo.resize((w, h), Image.BICUBIC)
            img.paste(fo, (int(800 - w / 2), int(780 - h / 2)), fo)


def _draw_figure_scene(img, sc, t_in: float):
    em = sc.get("emoji")
    if em and t_in >= 0:
        k = max(ease_out_back(t_in / POP_T), 0.02)
        bob = 14 * math.sin(2 * math.pi * 0.7 * t_in)
        angle = 6 * math.sin(2 * math.pi * 0.6 * t_in)
        _paste_emoji(img, em, W / 2, 800 + bob, EMOJI_SIZE * k, angle)


def _draw_mascot(img, sc, t: float, t_in: float, mouth_states=None):
    mascot = sc.get("mascot", "cu-thong-minh")
    if mascot in ("none", "off", False):
        return
    pose = sc.get("mascot_pose") or "talk_normal"
    from media.mascots import pose_paths
    available = pose_paths(mascot)
    has_open = pose + "_open" in available or (pose.startswith("talk_") and "talk_open" in available)
    speaking = sc["start"] <= t < sc["speak_end"]
    blink_age = (t + (sc["index"] * 0.37)) % 3.7
    blink = next((p for p in (pose + "_blink", "blink") if p in available), None)
    level = 0.0
    if mouth_states and speaking:
        from media.lipsync import OPEN
        state, level = mouth_states[min(int(t * FPS), len(mouth_states) - 1)]
        mouth_open = state == OPEN
    else:
        word = next(((t0, t1) for _, t0, t1 in sc["wt"] if t0 <= t < t1), None)
        mouth_open = bool(word and t - sc["start"] >= 1 / FPS and ((t - word[0]) * 8) % 1 < 0.5)
    if 3.55 <= blink_age < 3.67 and blink:
        pose = blink
    elif speaking and mouth_open:
        if pose + "_open" in available:
            pose = pose + "_open"
        elif pose.startswith("talk_") and "talk_open" in available:
            pose = "talk_open"
    m = mascot_image(pose, mascot) or mascot_image("talk_normal", mascot)
    if m is None:
        return
    slide = (1 - ease(min(max(t_in / 0.4, 0.0), 1.0))) * 220
    bob = 8 * math.sin(2 * math.pi * 0.8 * t)
    y = int(1410 - m.height + slide + bob - (10 * level if speaking and not has_open else 0))
    img.paste(m, (30, y), m)


def draw_subtitle(img, sc, t: float):
    wt = sc["wt"]
    if not wt:
        return
    cur = None
    for i, (_, t0, _) in enumerate(wt):
        if t0 <= t:
            cur = i
    if cur is None:
        return
    line = next((ln for ln in sc["sub_lines"] if cur in ln), None)
    if not line:
        return

    d = ImageDraw.Draw(img)
    font = ui_font(SUB_SIZE)
    space = font.getlength(" ")
    active = cur if wt[cur][1] <= t < wt[cur][2] else None
    age = t - wt[cur][1]
    pop = 1 + 0.1 * math.sin(math.pi * min(1.0, max(0.0, age / 0.22)))
    fonts = {i: ui_font(round(SUB_SIZE * pop)) if i == active else font for i in line}
    widths = [fonts[i].getlength(wt[i][0]) for i in line]
    total = sum(widths) + space * (len(line) - 1)
    x = (W - total) / 2
    y = SUB_Y - SUB_SIZE * 0.6
    for i, wd in zip(line, widths):
        txt = wt[i][0]
        key = _norm(txt)
        if i == active:
            fill = GREEN if key in sc["brands"] else GOLD
        elif key in sc["emphasis"]:
            fill = GOLD
        else:
            fill = WHITE
        d.text((x, y - (fonts[i].size - SUB_SIZE) / 2), txt, font=fonts[i], fill=fill, stroke_width=7, stroke_fill=INK)
        x += wd + space


def _draw_progress(img, frac: float):
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, PROGRESS_H], fill=(220, 205, 185))
    d.rectangle([0, 0, int(W * min(max(frac, 0.0), 1.0)), PROGRESS_H], fill=INK)


def compose(plan, t: float, mouth_states=None) -> bytes:
    sc = scene_at(plan, t)
    t_in = t - sc["start"]
    img = background()
    _draw_progress(img, t / plan[-1]["end"])

    if sc["tag"]:
        _draw_tag(img, sc["tag"])

    layout = sc["layout"]
    handlers = _get_handlers()
    if layout in handlers:
        handlers[layout](img, {**sc["data"], "_layout_duration": max(.1, sc["speak_end"]-sc["start"])}, t_in)
    elif layout == "card":
        _draw_card_scene(img, sc, t_in)
    elif layout == "pills":
        _draw_pills_scene(img, sc, t_in)
    elif layout == "icons":
        _draw_icons_scene(img, sc, t_in)
    else:
        _draw_figure_scene(img, sc, t_in)

    _draw_mascot(img, sc, t, t_in, mouth_states)
    draw_subtitle(img, sc, t)

    if not sc.get("_shared_transitions") and sc["index"] > 0 and t_in < 0.15:
        a = 0.6 * (1 - t_in / 0.15)
        img = Image.blend(img, Image.new("RGB", (W, H), CREAM), a)
    return img.tobytes()


def render(scenes, out_path, pad: float = PAD, work: str = "work", on_progress=None):
    plan = build_plan(scenes, pad)
    total = plan[-1]["end"]
    frames = int(round(total * FPS))

    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "20",
           out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(frames):
        proc.stdin.write(compose(plan, f / FPS))
        if on_progress and f % 15 == 0:
            on_progress(f + 1, frames)
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg dựng hình thất bại")
    return plan


def sfx_events(plan, offset: float, settings=None):
    sfx_dir = settings.sfx_path if settings else SFX_DIR
    ev = []
    for sc in plan:
        if not sc["sfx"]:
            continue
        if sc["index"] > 0:
            ev.append(("whoosh", sc["start"]))
        if sc["layout"] != "figure" or sc.get("emoji"):
            ev.append(("ding", sc["start"] + 0.3))
        for txt, t0, _ in sc["wt"]:
            if _norm(txt) in sc["emphasis"]:
                ev.append(("pop", t0))
    out = []
    for name, t in ev:
        p = os.path.join(sfx_dir, f"{name}.wav")
        if os.path.exists(p):
            out.append((p, t + offset))
    return out
