import math

from PIL import Image, ImageDraw

from . import intro, stickfigure
from .stickfigure import H, W

WAVE_HZ = 1.2          # số lần vẫy mỗi giây
HIP_Y = 900            # vị trí hông để người que nằm giữa khung hình (px)
TEXT_Y = 1480          # vị trí dọc của dòng chữ kết (px)
FADE_IN = 0.3          # thời gian mờ từ trắng vào (giây)
WHITE = (255, 255, 255)

# Tư thế vẫy thứ hai: cánh tay hạ thấp hơn một chút
WAVE_B = stickfigure.variant(
    stickfigure.POSES["wave"], rHand=(0.22, -0.36), rElbow=(0.2, -0.2))


def draw_text(img, lines, alpha):
    font = intro.load_font(90)
    d = ImageDraw.Draw(img)
    text = "\n".join(lines)
    bbox = d.multiline_textbbox((0, 0), text, font=font, align="center", spacing=16)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = (W - tw) / 2 - bbox[0]
    y = TEXT_Y - th / 2 - bbox[1]
    d.multiline_text((x, y), text, font=font, fill=intro.ink_at(alpha),
                     align="center", spacing=16)


def outro_frame(lines, t, duration):
    # Vẫy tay: trộn qua lại giữa hai tư thế theo hàm sin
    k = 0.5 + 0.5 * math.sin(2 * math.pi * WAVE_HZ * t)
    pose = stickfigure.blend(stickfigure.POSES["wave"], WAVE_B, k)

    # Nhún nhẹ theo nhịp vẫy
    bounce = 10 * abs(math.sin(math.pi * WAVE_HZ * t))
    img = stickfigure.draw_frame(pose, 0.0, hip_screen=(W / 2, HIP_Y - bounce))

    # Dòng chữ kết hiện ra sau 0.5 giây
    if lines:
        a = intro.ease(min(max((t - 0.5) / 0.5, 0.0), 1.0))
        draw_text(img, lines, a)

    # Mờ từ trắng vào đầu đoạn và mờ về trắng ở cuối đoạn
    fade = min(1.0, t / FADE_IN, (duration - t) / intro.OUT_T)
    if fade < 1.0:
        img = Image.blend(Image.new("RGB", (W, H), WHITE), img, max(fade, 0.0))
    return img


def make_outro(text, path, duration=2.5):
    """Tạo đoạn kết: người que vẫy tay và (tùy chọn) một dòng chữ."""
    intro.make_intro(text, path, duration, frame_fn=outro_frame)
