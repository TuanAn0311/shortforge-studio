from PIL import Image, ImageDraw

from . import intro, stickfigure
from .stickfigure import H, W

BG = (255, 255, 255)
ENTER_T = 0.9          # thời gian đi vào khung (giây)
JUMP_T = 0.6           # thời gian nhảy (giây)
LAND_T = ENTER_T + JUMP_T
JUMP_H = 140           # độ cao cú nhảy (px)
BASE_Y = 1350          # vị trí hông khi đứng trên "mặt đất" (px)
TITLE_Y_PX = 480       # tâm dọc của tiêu đề (px)


def ease(t):
    return t * t * (3 - 2 * t)


def draw_title(img, lines, alpha, scale_e):
    base_size = intro.TITLE_SIZE if len(lines) <= 2 else max(72, int(intro.TITLE_SIZE * 2.4 / len(lines)))
    font = intro.load_font(int(base_size * (0.85 + 0.15 * scale_e)))
    d = ImageDraw.Draw(img)
    text = "\n".join(lines)
    if text:
        bbox = d.multiline_textbbox((0, 0), text, font=font, align="center", spacing=20)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x = (W - tw) / 2 - bbox[0]
        y = TITLE_Y_PX - th / 2 - bbox[1]
        d.multiline_text((x, y), text, font=font, fill=intro.ink_at(alpha),
                         align="center", spacing=20)
    else:
        th = 0

    bar_w = int(360 * scale_e)
    bar_y = int(TITLE_Y_PX + th / 2 + 40)
    d.rectangle([W / 2 - bar_w / 2, bar_y, W / 2 + bar_w / 2, bar_y + 10],
                fill=intro.ink_at(alpha))


def stick_frame(lines, t, duration):
    if t < ENTER_T:
        pose = stickfigure.get_pose("walk", t)
        offset = -(1 - ease(t / ENTER_T))       # từ ngoài mép trái vào giữa
        hip_y = BASE_Y
    elif t < LAND_T:
        p = (t - ENTER_T) / JUMP_T
        pose = stickfigure.POSES["cheer"]
        offset = 0.0
        hip_y = BASE_Y - JUMP_H * 4 * p * (1 - p)   # parabol: lên rồi xuống
    else:
        pose = stickfigure.POSES["wave"]
        offset = 0.0
        hip_y = BASE_Y

    img = stickfigure.draw_frame(pose, offset, hip_screen=(W / 2, hip_y))

    title_t = t - LAND_T
    if title_t > 0:
        a = ease(min(title_t / intro.IN_T, 1.0))
        draw_title(img, lines, a, a)

    fade = min(1.0, max(0.0, (duration - t) / intro.OUT_T))
    if fade < 1.0:
        img = Image.blend(Image.new("RGB", (W, H), BG), img, fade)
    return img


def make_intro_stick(title, path, duration=3.0):
    intro.make_intro(title, path, duration, frame_fn=stick_frame)
