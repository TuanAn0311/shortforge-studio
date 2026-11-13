from __future__ import annotations

from PIL import ImageDraw

from media import cream_renderer as cr
from media.stickfigure import W

TOP = 360          # vùng nội dung bắt đầu từ đây
BOT = 800          # và kết thúc ở đây, để không chồng lên Cú và phụ đề
BAR_COLORS = [cr.ORANGE, cr.GREEN, cr.GOLD, (70, 120, 220)]


def _p(t_in: float, start: float, dur: float) -> float:
    """Tiến độ 0..1 của một phần tử có thời điểm bắt đầu."""
    return cr.ease(min(max((t_in - start) / dur, 0.0), 1.0))


def _pop(t_in: float, start: float, dur: float = 0.35) -> float:
    """Hiệu ứng nảy, trả về 0 trước thời điểm bắt đầu."""
    if t_in < start:
        return 0.0
    return cr.ease_out_back((t_in - start) / dur)


def _count(value, p: float) -> str:
    """Số đếm tăng dần từ 0 đến giá trị. Chuỗi không phải số thì giữ nguyên."""
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    shown = v * p
    return str(int(round(shown))) if v.is_integer() else f"{shown:.1f}"


def draw_bignum(img, data: dict, t_in: float) -> None:
    """Một con số hoặc giá trị lớn bật ra và đếm tăng dần."""
    k = _pop(t_in, 0.15, 0.4)
    if k <= 0.01:
        return
    d = ImageDraw.Draw(img)
    p = _p(t_in, 0.15, 0.8)
    big = _count(data.get("big", ""), p)
    size = max(40, int(300 * min(k, 1.0)))
    d.text((W / 2, 500), big, font=cr.ui_font(size), fill=cr.ORANGE,
           anchor="mm", stroke_width=10, stroke_fill=cr.INK)
    unit = data.get("unit", "")
    if unit and p > 0.9:
        d.text((W / 2, 665), str(unit), font=cr.ui_font(56), fill=cr.INK, anchor="mm")
    cap = data.get("caption", "")
    if cap and t_in > 0.9:
        f = cr.ui_font(44)
        for j, ln in enumerate(cr.wrap_px(str(cap), f, 900)[:2]):
            d.text((W / 2, 740 + j * 54), ln, font=f, fill=cr.INK, anchor="mm")


def draw_bars(img, data: dict, t_in: float) -> None:
    """Biểu đồ cột (2 đến 4 cột) tăng dần theo chiều cao."""
    bars = data.get("bars") or []
    if not bars:
        return
    d = ImageDraw.Draw(img)
    bars = bars[:4]
    n = len(bars)
    slot = min(220, (W - 120) / n)
    x0 = (W - slot * n) / 2
    top_v = max((abs(float(v)) for _, v in bars), default=1.0) or 1.0
    base = BOT - 50
    max_h = base - (TOP + 80)
    bar_w = int(slot * 0.6)
    unit = str(data.get("unit") or "")

    d.line([(x0 + 16, base), (x0 + slot * n - 16, base)], fill=cr.INK, width=5)

    for i, item in enumerate(bars):
        label, val = item[0], float(item[1])
        p = _p(t_in, 0.15 + i * 0.15, 0.65)
        cx = x0 + slot * (i + 0.5)
        h = max(8, int(max_h * (abs(val) / top_v) * p))
        bx0 = int(cx - bar_w / 2)
        bx1 = int(cx + bar_w / 2)
        by0 = int(base - h)
        color = BAR_COLORS[i % len(BAR_COLORS)]
        if p > 0.01:
            d.rounded_rectangle([bx0, by0, bx1, base], radius=14,
                                fill=color, outline=cr.INK, width=4)
            shown = _count(val, p)
            val_txt = f"{shown}{unit}" if unit else shown
            d.text((cx, by0 - 26), val_txt, font=cr.ui_font(36),
                   fill=cr.INK, anchor="mm")

        lbl_lines = cr.wrap_px(str(label), cr.ui_font(30), int(slot - 12))[:2]
        for j, ln in enumerate(lbl_lines):
            d.text((cx, base + 22 + j * 34), ln, font=cr.ui_font(30),
                   fill=cr.INK, anchor="mm")


def draw_steps(img, data: dict, t_in: float) -> None:
    """Quy trình có thứ tự (3 đến 4 bước) hiện lần lượt từ trên xuống."""
    steps = (data.get("steps") or [])[:4]
    if not steps:
        return
    d = ImageDraw.Draw(img)
    n = len(steps)
    usable_h = BOT - TOP
    gap = 16
    row_h = min(110, int((usable_h - gap * (n - 1)) / n))
    total_h = n * row_h + (n - 1) * gap
    y_start = TOP + (usable_h - total_h) // 2
    x0, x1 = 90, W - 90
    f_step = cr.ui_font(38)
    f_num = cr.ui_font(34)

    for i, step in enumerate(steps):
        k = _pop(t_in, 0.12 + i * 0.32, 0.35)
        if k <= 0.01:
            continue
        alpha_y = int((1.0 - min(k, 1.0)) * 28)
        ry0 = y_start + i * (row_h + gap) + alpha_y
        ry1 = ry0 + row_h
        d.rounded_rectangle([x0 + 5, ry0 + 6, x1 + 5, ry1 + 6], radius=22, fill=cr.INK)
        d.rounded_rectangle([x0, ry0, x1, ry1], radius=22,
                            fill=cr.WHITE, outline=cr.INK, width=4)
        badge_r = min(28, row_h // 2 - 10)
        bx, by = x0 + 52, (ry0 + ry1) // 2
        color = BAR_COLORS[i % len(BAR_COLORS)]
        d.ellipse([bx - badge_r, by - badge_r, bx + badge_r, by + badge_r],
                  fill=color, outline=cr.INK, width=3)
        num_fill = cr.INK if color == cr.GOLD else cr.WHITE
        d.text((bx, by), str(i + 1), font=f_num, fill=num_fill, anchor="mm")

        lines = cr.wrap_px(str(step), f_step, x1 - x0 - 130)[:2]
        line_h = 42
        ty = by - ((len(lines) - 1) * line_h) // 2
        for j, ln in enumerate(lines):
            d.text((x0 + 105, ty + j * line_h), ln, font=f_step,
                   fill=cr.INK, anchor="lm")


def draw_compare(img, data: dict, t_in: float) -> None:
    """Hai cột đối lập (Trái / Phải), mỗi bên 2 đến 3 ý."""
    left = data.get("left") or {}
    right = data.get("right") or {}
    if not left and not right:
        return
    d = ImageDraw.Draw(img)
    col_w = 435
    gap = 40
    x_left = (W - (2 * col_w + gap)) // 2
    x_right = x_left + col_w + gap
    y0, y1 = TOP + 10, BOT

    cols = [
        (left, x_left, 0.15, (255, 240, 236), cr.ORANGE),
        (right, x_right, 0.75, (234, 248, 240), cr.GREEN),
    ]
    f_hdr = cr.ui_font(38)
    f_item = cr.ui_font(31)

    for col, cx0, start_t, bg_tint, hdr_color in cols:
        k = _pop(t_in, start_t, 0.38)
        if k <= 0.01:
            continue
        shift = int((1.0 - min(k, 1.0)) * 30)
        cx1 = cx0 + col_w
        cy0, cy1 = y0 + shift, y1 + shift
        d.rounded_rectangle([cx0 + 6, cy0 + 6, cx1 + 6, cy1 + 6], radius=24, fill=cr.INK)
        d.rounded_rectangle([cx0, cy0, cx1, cy1], radius=24,
                            fill=bg_tint, outline=cr.INK, width=4)
        hdr_h = 74
        d.rounded_rectangle([cx0, cy0, cx1, cy0 + hdr_h], radius=24,
                            fill=hdr_color, outline=cr.INK, width=4)
        d.rectangle([cx0, cy0 + hdr_h - 24, cx1, cy0 + hdr_h], fill=hdr_color)
        d.line([(cx0, cy0 + hdr_h), (cx1, cy0 + hdr_h)], fill=cr.INK, width=4)

        title = str(col.get("title", ""))
        d.text(((cx0 + cx1) // 2, cy0 + hdr_h // 2), title,
               font=f_hdr, fill=cr.WHITE, anchor="mm")

        items = (col.get("items") or [])[:3]
        iy = cy0 + hdr_h + 28
        for idx, item in enumerate(items):
            p_item = _p(t_in, start_t + 0.15 + idx * 0.18, 0.28)
            if p_item <= 0.05:
                continue
            lines = cr.wrap_px(f"• {item}", f_item, col_w - 44)[:2]
            for ln in lines:
                d.text((cx0 + 22, iy), ln, font=f_item, fill=cr.INK, anchor="lt")
                iy += 38
            iy += 16


def draw_checklist(img, data: dict, t_in: float) -> None:
    """Danh sách việc cần làm (3 đến 4 mục) với dấu tick bật ra từng dòng."""
    checks = (data.get("checks") or [])[:4]
    if not checks:
        return
    d = ImageDraw.Draw(img)
    n = len(checks)
    usable_h = BOT - TOP
    gap = 16
    row_h = min(105, int((usable_h - gap * (n - 1)) / n))
    total_h = n * row_h + (n - 1) * gap
    y_start = TOP + (usable_h - total_h) // 2
    x0, x1 = 90, W - 90
    f_item = cr.ui_font(36)

    for i, item in enumerate(checks):
        k = _pop(t_in, 0.12 + i * 0.30, 0.35)
        if k <= 0.01:
            continue
        ry0 = y_start + i * (row_h + gap)
        ry1 = ry0 + row_h
        d.rounded_rectangle([x0 + 5, ry0 + 6, x1 + 5, ry1 + 6], radius=20, fill=cr.INK)
        d.rounded_rectangle([x0, ry0, x1, ry1], radius=20,
                            fill=cr.WHITE, outline=cr.INK, width=4)

        bx, by = x0 + 52, (ry0 + ry1) // 2
        r = 22
        tick_k = _pop(t_in, 0.25 + i * 0.30, 0.28)
        box_fill = cr.GREEN if tick_k > 0.15 else cr.CREAM
        d.rounded_rectangle([bx - r, by - r, bx + r, by + r], radius=8,
                            fill=box_fill, outline=cr.INK, width=3)
        if tick_k > 0.2:
            d.line([(bx - 10, by + 1), (bx - 2, by + 10), (bx + 12, by - 9)],
                   fill=cr.WHITE, width=5)

        lines = cr.wrap_px(str(item), f_item, x1 - x0 - 130)[:2]
        line_h = 40
        ty = by - ((len(lines) - 1) * line_h) // 2
        for j, ln in enumerate(lines):
            d.text((x0 + 102, ty + j * line_h), ln, font=f_item,
                   fill=cr.INK, anchor="lm")


def draw_quote(img, data: dict, t_in: float) -> None:
    """Bong bóng lời nói lớn cho một nhận định cần nhấn mạnh."""
    k = _pop(t_in, 0.12, 0.4)
    if k <= 0.01:
        return
    d = ImageDraw.Draw(img)
    x0, x1 = 90, W - 90
    y0, y1 = TOP + 20, BOT - 55
    d.rounded_rectangle([x0 + 8, y0 + 8, x1 + 8, y1 + 8], radius=34, fill=cr.INK)
    d.rounded_rectangle([x0, y0, x1, y1], radius=34,
                        fill=cr.WHITE, outline=cr.INK, width=5)

    # Đuôi bong bóng hướng về phía Cú Thông Minh ở góc dưới trái
    tail = [(250, y1 - 2), (210, y1 + 52), (320, y1 - 2)]
    d.polygon(tail, fill=cr.WHITE)
    d.line([tail[0], tail[1], tail[2]], fill=cr.INK, width=5)

    d.text((x0 + 36, y0 + 18), "“", font=cr.ui_font(96), fill=cr.ORANGE, anchor="lt")

    quote = str(data.get("quote") or "")
    f_q = cr.ui_font(44)
    lines = cr.wrap_px(quote, f_q, x1 - x0 - 130)[:5]
    line_h = 54
    cy = (y0 + y1) // 2 - (len(lines) - 1) * line_h // 2 - 12
    for j, ln in enumerate(lines):
        d.text(((x0 + x1) // 2, cy + j * line_h), ln, font=f_q,
               fill=cr.INK, anchor="mm")

    who = str(data.get("who") or "")
    if who:
        d.text((x1 - 40, y1 - 30), f"— {who}", font=cr.ui_font(32),
               fill=cr.MUTED, anchor="rb")


HANDLERS = {
    "bignum": draw_bignum,
    "bars": draw_bars,
    "steps": draw_steps,
    "compare": draw_compare,
    "checklist": draw_checklist,
    "quote": draw_quote,
}
