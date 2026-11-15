"""Animated diagrams, a weekly calendar and section cards for cream scenes."""
from __future__ import annotations

import math
from PIL import ImageDraw
from media import cream_renderer as cr
from media.cream_layouts import TOP, BOT, _p, _pop
from media.stickfigure import W

PALETTE = [(214, 242, 226), (255, 236, 190), (210, 225, 250), (250, 224, 214)]
ACCENT = {"orange": cr.ORANGE, "green": cr.GREEN, "gold": cr.GOLD,
          "blue": (70, 120, 220), "purple": (140, 90, 220)}
DAYS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]


def _color(data):
    return ACCENT.get(str(data.get("accent", "orange")).lower(), cr.ORANGE)


def _lines(d, text, x, y, width, size=44, limit=3, color=cr.INK):
    font = cr.ui_font(size)
    lines = cr.wrap_px(str(text), font, width)[:limit]
    for j, line in enumerate(lines):
        d.text((x, y + (j - (len(lines) - 1) / 2) * (size + 6)), line,
               font=font, fill=color, anchor="mm")


def draw_cycle(img, data, t_in):
    nodes = data.get("nodes", [])[:4]
    if len(nodes) < 2:
        return
    d = ImageDraw.Draw(img)
    cx, cy, radius = W / 2, (TOP + BOT) / 2, 165
    points = [(cx + 290 * math.cos(-math.pi / 2 + 2 * math.pi * i / len(nodes)),
               cy + radius * math.sin(-math.pi / 2 + 2 * math.pi * i / len(nodes))) for i in range(len(nodes))]
    for i, (x, y) in enumerate(points):
        p = _p(t_in, .45 + i * .4, .3)
        nx, ny = points[(i + 1) % len(nodes)]
        if p > 0:
            ex, ey = x + (nx - x) * p, y + (ny - y) * p
            d.line([(x, y), (ex, ey)], fill=_color(data), width=6)
            angle = math.atan2(ny - y, nx - x)
            d.polygon([(ex, ey), (ex - 18 * math.cos(angle - .5), ey - 18 * math.sin(angle - .5)),
                       (ex - 18 * math.cos(angle + .5), ey - 18 * math.sin(angle + .5))], fill=_color(data))
    for i, (x, y) in enumerate(points):
        k = min(_pop(t_in, .1 + i * .4), 1)
        if k <= .01:
            continue
        rx, ry = 125 * k, 66 * k
        d.rounded_rectangle((x-rx, y-ry, x+rx, y+ry), radius=30, fill=cr.WHITE, outline=_color(data), width=6)
        if k > .9:
            _lines(d, nodes[i], x, y, 220, 34, 3)
    if data.get("center") and t_in > len(nodes) * .4:
        _lines(d, data["center"], cx, cy, 240, 34, 2, _color(data))


def draw_stack(img, data, t_in):
    tiers = data.get("tiers", [])[:4]
    if not tiers:
        return
    d = ImageDraw.Draw(img)
    height = (BOT - TOP - 12 * (len(tiers)-1)) / len(tiers)
    for i, text in enumerate(tiers):
        k = min(_pop(t_in, .1 + i * .35), 1)
        if k <= .01:
            continue
        width = (880 - i * 130) * k
        bottom = BOT - i * (height + 12)
        d.rounded_rectangle((W/2-width/2, bottom-height*k, W/2+width/2, bottom), radius=20,
                            fill=PALETTE[i], outline=cr.INK, width=4)
        if k > .9:
            _lines(d, text, W/2, bottom-height/2, width-50, 42, 2)


def draw_calendar(img, data, t_in):
    days = (data.get("days") or DAYS)[:7]
    marked = set(data.get("marked", []))
    d = ImageDraw.Draw(img)
    cw, gap, y = min(120, (W-120-12*(len(days)-1))/len(days)), 12, TOP+80
    left = (W - (cw*len(days)+gap*(len(days)-1)))/2
    for i, day in enumerate(days):
        k = min(_pop(t_in, .1+i*.12), 1)
        if k <= .01:
            continue
        x = left+i*(cw+gap)
        on = i in marked and t_in > .5+i*.12
        d.rounded_rectangle((x, y+150*(1-k), x+cw, y+150), radius=20,
                            fill=_color(data) if on else cr.WHITE, outline=cr.INK, width=4)
        if k > .9:
            _lines(d, day, x+cw/2, y+36, cw-10, 32, 1)
            if on:
                d.line([(x+cw*.25,y+95),(x+cw*.43,y+120),(x+cw*.8,y+70)], fill=cr.INK, width=8)
    if t_in > .8:
        _lines(d, data.get("label", ""), W/2, y+240, 900, 44, 2)


def draw_typewriter(img, data, t_in):
    text = str(data.get("text", ""))
    if not text:
        return
    d = ImageDraw.Draw(img)
    font = cr.ui_font(60)
    lines = cr.wrap_px(text, font, 860)[:5]
    total = sum(map(len, lines))
    duration = max(.1, float(data.get("_layout_duration", 5)) - .3)
    remaining = min(total, int(max(0, t_in-.1) * max(18, total/duration)))
    top = (TOP+BOT)/2 - (len(lines)-1)*42
    caret = None
    for j, line in enumerate(lines):
        take = min(len(line), remaining)
        remaining -= take
        y = top+j*84
        d.text((110,y), line[:take], font=font, fill=cr.INK, anchor="lm")
        if caret is None and take < len(line):
            caret = (116+font.getlength(line[:take]), y)
    if caret is None:
        caret = (116+font.getlength(lines[-1]), top+(len(lines)-1)*84)
    if int(t_in*2) % 2 == 0:
        x,y = caret
        d.rectangle((x,y-28,x+6,y+28), fill=cr.INK)


def draw_chapter(img, data, t_in):
    if t_in <= .1:
        return
    d = ImageDraw.Draw(img)
    col = _color(data)
    k = min(_pop(t_in, .1, .4), 1)
    label = str(data.get("chapter", ""))
    if label:
        width = min(900, cr.ui_font(44).getlength(label)+60)*k
        d.rounded_rectangle((W/2-width/2,TOP+30,W/2+width/2,TOP+100), radius=30, fill=col)
        if k > .9:
            _lines(d,label,W/2,TOP+65,840,44,1,cr.WHITE)
    _lines(d,str(data.get("title", "")).upper(), W/2, TOP+250, 900, 80, 3)
    bar = 360*_p(t_in,.4,.6)
    d.rectangle((W/2-bar/2,BOT-10,W/2+bar/2,BOT+4),fill=col)


HANDLERS = {"cycle": draw_cycle, "stack": draw_stack, "calendar": draw_calendar,
            "typewriter": draw_typewriter, "chapter": draw_chapter}
REQUIRED = {"cycle": ["nodes"], "stack": ["tiers"], "calendar": ["marked"],
            "typewriter": ["text"], "chapter": ["title"]}
