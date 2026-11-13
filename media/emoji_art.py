import os

from PIL import Image, ImageDraw, ImageFont

from media.theme import ROOT

EMOJI_FONTS = [
    r"C:\Windows\Fonts\seguiemj.ttf",                     # Windows
    os.path.join(ROOT, "fonts", "NotoColorEmoji.ttf"),    # dự phòng: tải Noto Color Emoji
]

_font = None
_cache = {}


def _load_font():
    global _font
    if _font is None:
        for p in EMOJI_FONTS:
            try:
                _font = ImageFont.truetype(p, 109)
                break
            except OSError:
                continue
    return _font


def get(ch, size):
    """Trả về ảnh RGBA của emoji với chiều rộng size px, hoặc None nếu không render được."""
    if ch not in _cache:
        f = _load_font()
        base = None
        if f is not None:
            canvas = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
            ImageDraw.Draw(canvas).text((10, 10), ch, font=f, embedded_color=True)
            bb = canvas.getbbox()
            if bb:
                base = canvas.crop(bb)
                base.thumbnail((512, 512), Image.LANCZOS)
        _cache[ch] = base
    base = _cache[ch]
    if base is None:
        return None
    if size == base.width:
        return base
    return base.resize((size, max(1, int(base.height * size / base.width))), Image.LANCZOS)