from __future__ import annotations

from PIL import ImageDraw

from media import cream_renderer as cr
from media.cream_layouts import BOT, TOP, _count, _p, _pop
from media.stickfigure import W

RED_C = (220, 60, 60)
GREEN_C = (46, 150, 86)
BLUE_C = (70, 120, 220)
PURPLE_C = (140, 90, 220)
ACCENT = {
    "orange": cr.ORANGE, "green": cr.GREEN, "gold": cr.GOLD,
    "blue": BLUE_C, "purple": PURPLE_C,
}


def _color(data, default="orange"):
    return ACCENT.get(str(data.get("accent", default)).lower(), ACCENT[default])


def draw_timeline(img, data, t_in):
    items = (data.get("items") or [])[:4]
    if not items:
        return
    d = ImageDraw.Draw(img)
    col = _color(data)
    n = len(items)
    gap = (BOT - TOP) / n
    x = 200
    f_when, f_txt = cr.ui_font(40), cr.ui_font(46)
    for i, it in enumerate(items):
        start = 0.2 + i * 0.45
        k = _pop(t_in, start, 0.35)
        if k <= 0.01:
            continue
        cy = TOP + gap * i + gap / 2
        if i < n - 1 and t_in > start + 0.3:
            ny = TOP + gap * (i + 1) + gap / 2
            d.line([(x, cy), (x, ny)], fill=cr.INK, width=6)
        r = max(4, int(20 * min(k, 1.2)))
        d.ellipse([x - r, cy - r, x + r, cy + r], fill=col, outline=cr.INK, width=4)
        d.text((x + 50, cy - 44), str(it.get("when", "")), font=f_when, fill=col, anchor="la")
        for j, ln in enumerate(cr.wrap_px(str(it.get("text", "")), f_txt, W - x - 130)[:2]):
            d.text((x + 50, cy - 6 + j * 56), ln, font=f_txt, fill=cr.INK, anchor="la")


def draw_ranking(img, data, t_in):
    items = (data.get("items") or [])[:4]
    if not items:
        return
    d = ImageDraw.Draw(img)
    n = len(items)
    gap = (BOT - TOP) / n
    order = list(range(n))[::-1] if data.get("reveal") == "bottom" else list(range(n))
    f_txt, f_num = cr.ui_font(50), cr.ui_font(48)
    for step, i in enumerate(order):
        start = 0.2 + step * 0.45
        k = _pop(t_in, start, 0.35)
        if k <= 0.01:
            continue
        cy = TOP + gap * i + gap / 2
        x0 = 80 + (1 - min(k, 1.0)) * 200
        x1 = W - 80
        is_top = i == 0
        fill = _color(data) if is_top else cr.WHITE
        d.rounded_rectangle([x0, cy - gap * 0.38, x1, cy + gap * 0.38],
                            radius=28, fill=fill, outline=cr.INK, width=5)
        d.text((x0 + 60, cy), f"#{i + 1}", font=f_num, fill=cr.INK, anchor="mm")
        text = (cr.wrap_px(str(items[i]), f_txt, x1 - x0 - 150) or [""])[0]
        d.text((x0 + 130, cy), text, font=f_txt, fill=cr.INK, anchor="lm")


def draw_progress(img, data, t_in):
    value = max(0.0, min(100.0, float(data.get("value", 0))))
    d = ImageDraw.Draw(img)
    col = _color(data)
    p = _p(t_in, 0.15, 1.0)
    cx = W / 2
    label = str(data.get("label", ""))
    if data.get("variant") == "ring":
        cy, R = 520, 200
        d.arc([cx - R, cy - R, cx + R, cy + R], start=-90, end=270,
              fill=(230, 220, 200), width=48)
        end = -90 + 360 * value / 100 * p
        if end > -90:
            d.arc([cx - R, cy - R, cx + R, cy + R], start=-90, end=end, fill=col, width=48)
        d.text((cx, cy), _count(value, p) + "%", font=cr.ui_font(120), fill=cr.INK, anchor="mm")
        label_y = cy + R + 40
    else:
        cy = 520
        x0, x1 = 100, W - 100
        d.rounded_rectangle([x0, cy - 40, x1, cy + 40], radius=40, fill=(230, 220, 200))
        end_x = x0 + (x1 - x0) * value / 100 * p
        if end_x > x0 + 80:
            d.rounded_rectangle([x0, cy - 40, end_x, cy + 40], radius=40, fill=col)
        d.text((cx, cy - 140), _count(value, p) + "%", font=cr.ui_font(150),
               fill=cr.INK, anchor="mm")
        label_y = cy + 90
    if label and p > 0.8:
        for j, ln in enumerate(cr.wrap_px(label, cr.ui_font(48), 860)[:2]):
            d.text((cx, label_y + j * 60), ln, font=cr.ui_font(48), fill=cr.INK, anchor="mm")


def draw_grid(img, data, t_in):
    cells = (data.get("cells") or [])[:4]
    if not cells:
        return
    d = ImageDraw.Draw(img)
    col = _color(data)
    cw, ch = 440, 190
    positions = [(80, TOP + 40), (W - 80 - cw, TOP + 40),
                 (80, TOP + 40 + ch + 20), (W - 80 - cw, TOP + 40 + ch + 20)]
    f_big, f_small = cr.ui_font(78), cr.ui_font(36)
    for i, cell in enumerate(cells):
        k = _pop(t_in, 0.2 + i * 0.3, 0.4)
        if k <= 0.01:
            continue
        x, y = positions[i]
        s = min(k, 1.0)
        x0 = x + cw * (1 - s) / 2
        y0 = y + ch * (1 - s) / 2
        d.rounded_rectangle([x0, y0, x0 + cw * s, y0 + ch * s],
                            radius=28, fill=cr.WHITE, outline=cr.INK, width=5)
        if s > 0.8:
            d.text((x0 + cw / 2, y0 + 60), str(cell.get("big", "")),
                   font=f_big, fill=col, anchor="mm")
            for j, ln in enumerate(cr.wrap_px(str(cell.get("small", "")), f_small, cw - 40)[:2]):
                d.text((x0 + cw / 2, y0 + 120 + j * 40), ln,
                       font=f_small, fill=cr.INK, anchor="mm")


def draw_versus(img, data, t_in):
    a, b = str(data.get("a", "")), str(data.get("b", ""))
    if not a or not b:
        return
    d = ImageDraw.Draw(img)
    f = cr.ui_font(92)
    cy = (TOP + BOT) / 2
    for txt, x0, color, start, side in (
        (a, W * 0.27, cr.ORANGE, 0.15, -1),
        (b, W * 0.73, cr.GREEN, 0.35, 1),
    ):
        k = _pop(t_in, start, 0.4)
        if k <= 0.01:
            continue
        off = (1 - min(k, 1.0)) * side * W * 0.4
        lines = cr.wrap_px(txt.upper(), f, 380)[:3]
        for j, ln in enumerate(lines):
            y = cy + (j - (len(lines) - 1) / 2) * 100
            d.text((x0 + off, y), ln, font=f, fill=color, anchor="mm",
                   stroke_width=8, stroke_fill=cr.INK)
    k = _pop(t_in, 0.6, 0.4)
    if k > 0.01:
        r = 70 * min(k, 1.2)
        d.ellipse([W / 2 - r, cy - r, W / 2 + r, cy + r], fill=cr.INK)
        d.text((W / 2, cy), "VS", font=cr.ui_font(56), fill=cr.WHITE, anchor="mm")


def draw_myth(img, data, t_in):
    rows = (data.get("rows") or [])[:3]
    if not rows:
        return
    d = ImageDraw.Draw(img)
    n = len(rows)
    gap = (BOT - TOP) / n
    f_m = cr.ui_font(44)
    f_f = cr.ui_font(48)
    for i, row in enumerate(rows):
        start = 0.2 + i * 0.7
        if _pop(t_in, start, 0.35) <= 0.01:
            continue
        cy = TOP + gap * i + gap / 2
        myth = (cr.wrap_px(str(row.get("myth", "")), f_m, W - 160) or [""])[0]
        d.text((80, cy - 60), "Hiểu lầm:", font=cr.ui_font(30), fill=cr.MUTED, anchor="la")
        d.text((80, cy - 10), myth, font=f_m, fill=cr.MUTED, anchor="lm")
        strike = _p(t_in, start + 0.4, 0.3) * f_m.getlength(myth)
        d.line([(80, cy - 10), (80 + strike, cy - 10)], fill=RED_C, width=8)
        if t_in > start + 0.8:
            fact = (cr.wrap_px("→ " + str(row.get("fact", "")), f_f, W - 160) or [""])[0]
            d.text((80, cy + 60), fact, font=f_f, fill=GREEN_C, anchor="lm")


def draw_question(img, data, t_in):
    q = str(data.get("question", ""))
    if not q:
        return
    d = ImageDraw.Draw(img)
    if _pop(t_in, 0.1, 0.4) > 0.01:
        f = cr.ui_font(88)
        for j, ln in enumerate(cr.wrap_px(q.upper(), f, 900)[:2]):
            d.text((W / 2, TOP + 120 + j * 110), ln, font=f, fill=cr.INK, anchor="mm",
                   stroke_width=6, stroke_fill=cr.WHITE)
    ans = str(data.get("answer", ""))
    k = _pop(t_in, 1.0, 0.4)
    if ans and k > 0.01:
        f2 = cr.ui_font(72)
        lines = cr.wrap_px(ans, f2, 860)[:2]
        h = len(lines) * 90 + 60
        y = BOT - h - 10
        d.rounded_rectangle([W / 2 - 430, y, W / 2 + 430, y + h], radius=30,
                            fill=_color(data), outline=cr.INK, width=5)
        for j, ln in enumerate(lines):
            d.text((W / 2, y + 30 + 45 + j * 90), ln, font=f2, fill=cr.INK, anchor="mm")


def draw_bubble(img, data, t_in):
    text = str(data.get("text", ""))
    if not text:
        return
    k = _pop(t_in, 0.15, 0.4)
    if k <= 0.01:
        return
    d = ImageDraw.Draw(img)
    f = cr.ui_font(52)
    lines = cr.wrap_px(text, f, 820)[:4]
    lh, w = 70, 880
    h = len(lines) * lh + 70
    s = min(k, 1.0)
    cx, y0 = W / 2, TOP + 40
    x0, x1 = cx - w / 2 * s, cx + w / 2 * s
    yb = y0 + h * s
    d.polygon([(cx - 60, yb - 4), (cx - 130, yb + 90 * s), (cx + 10, yb - 4)],
              fill=cr.WHITE, outline=cr.INK)
    d.rounded_rectangle([x0, y0, x1, yb], radius=40, fill=cr.WHITE, outline=cr.INK, width=6)
    if s > 0.9:
        for j, ln in enumerate(lines):
            d.text((cx, y0 + 35 + lh / 2 + j * lh), ln, font=f, fill=cr.INK, anchor="mm")


def draw_highlight(img, data, t_in):
    text = str(data.get("text", "")).upper()
    mark = str(data.get("mark", "")).upper()
    if not text:
        return
    d = ImageDraw.Draw(img)
    f = cr.ui_font(84)
    lines = cr.wrap_px(text, f, 900)[:4]
    cy0 = (TOP + BOT) / 2 - (len(lines) - 1) * 55
    p = _p(t_in, 0.2, 0.4)
    rows = []
    for j, ln in enumerate(lines):
        y = cy0 + j * 110
        left = W / 2 - f.getlength(ln) / 2
        if mark and mark in ln and p > 0:
            i0 = ln.index(mark)
            pre = f.getlength(ln[:i0])
            mw = f.getlength(mark)
            d.rectangle([left + pre - 8, y - 40, left + pre + mw * p + 8, y + 30], fill=cr.GOLD)
        rows.append((ln, y))
    for ln, y in rows:
        d.text((W / 2, y), ln, font=f, fill=cr.INK, anchor="mm")


NEW_HANDLERS = {
    "timeline": draw_timeline,
    "ranking": draw_ranking,
    "progress": draw_progress,
    "grid": draw_grid,
    "versus": draw_versus,
    "myth": draw_myth,
    "question": draw_question,
    "bubble": draw_bubble,
    "highlight": draw_highlight,
}

NEW_REQUIRED = {
    "timeline": ["items"], "ranking": ["items"], "progress": ["value"],
    "grid": ["cells"], "versus": ["a", "b"], "myth": ["rows"],
    "question": ["question"], "bubble": ["text"], "highlight": ["text"],
}
