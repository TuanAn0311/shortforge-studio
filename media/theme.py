import os
import random
import uuid

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BG = (17, 17, 17)
LINE = (38, 36, 30)
GOLD = (255, 217, 102)
BG = (17, 17, 17)

PIXEL_FONTS = [
    os.path.join(ROOT, "fonts", "pixel-vn.ttf"),   # đặt font pixel hỗ trợ tiếng Việt vào đây
    r"C:\Windows\Fonts\arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

_font_cache = {}


def pixel_font(size):
    if size not in _font_cache:
        for p in PIXEL_FONTS:
            try:
                _font_cache[size] = ImageFont.truetype(p, size)
                break
            except OSError:
                continue
        else:
            raise RuntimeError("Không tìm thấy font, hãy đặt file vào thư mục fonts/")
    return _font_cache[size]


def background(work):
    """Nền đen có họa tiết đồng xu và ngôi sao mờ. Vẽ một lần rồi lưu lại."""
    os.makedirs(work, exist_ok=True)
    path = os.path.join(work, "bg_pattern.png")
    if os.path.exists(path):
        return Image.open(path).convert("RGB")

    rnd = random.Random(7)
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    for _ in range(90):
        x, y, r = rnd.randint(0, W), rnd.randint(0, H), rnd.randint(30, 90)
        d.ellipse([x - r, y - r, x + r, y + r], outline=LINE, width=4)
    for _ in range(120):
        x, y, s = rnd.randint(0, W), rnd.randint(0, H), rnd.randint(6, 16)
        k = s * 0.3
        d.polygon([(x, y - s), (x + k, y - k), (x + s, y), (x + k, y + k),
                   (x, y + s), (x - k, y + k), (x - s, y), (x - k, y - k)], fill=LINE)
    temporary = path + "." + uuid.uuid4().hex + ".tmp.png"
    img.save(temporary)
    os.replace(temporary, path)
    return img
