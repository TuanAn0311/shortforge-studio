from __future__ import annotations

import math
import os
import subprocess

from PIL import Image, ImageDraw

from media import cream_renderer as cr
from media.stickfigure import FPS, H, W, ease

OUT_PATH = "cu_outro.mp4"
DURATION = 4.0
POSE_FILE = os.path.join("assets", "mascots", "cu-thong-minh", "poses_norm", "idea_thankyou.png")
SPRITE = 900
SPRITE_TOP = 260
NAME = "CÚ THÔNG MINH"
NAME_Y = 1330
PILL_A = "THEO DÕI"
PILL_B = "THÍCH & CHIA SẺ"
PILL1_Y = 1490
PILL2_Y = 1610
SPARKLES = [(170, 430), (910, 400), (140, 900), (940, 930), (540, 190)]
FADE_T = 0.35


def ease_out_back(x: float) -> float:
    return cr.ease_out_back(x)


def _text_img(text: str, size: int):
    font = cr.ui_font(size)
    l, t, r, b = font.getbbox(text)
    w, h = math.ceil(r - l) + 40, math.ceil(b - t) + 40
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(img).text(
        (20 - l, 20 - t), text, font=font, fill=cr.GOLD + (255,),
        stroke_width=8, stroke_fill=cr.INK + (255,))
    return img


def _load_assets():
    sprite = Image.open(POSE_FILE).convert("RGBA").resize((SPRITE, SPRITE), Image.LANCZOS)
    return {
        "base": cr.background(),
        "cream": Image.new("RGB", (W, H), cr.CREAM),
        "sprite": sprite,
        "name": _text_img(NAME, 100),
        "pill_a": cr._pill(PILL_A, cr.PILL_STYLES[0][0], cr.PILL_STYLES[0][1], size=60),
        "pill_b": cr._pill(PILL_B, cr.PILL_STYLES[1][0], cr.PILL_STYLES[1][1], size=60),
    }


def _paste_scaled(img, src, cx, cy, k):
    if k <= 0.01:
        return
    w, h = max(1, int(src.width * k)), max(1, int(src.height * k))
    s = src.resize((w, h), Image.BICUBIC)
    img.paste(s, (int(cx - w / 2), int(cy - h / 2)), s)


def compose(a, t: float) -> bytes:
    img = a["base"].copy()

    # 1. Nhân vật bay lên, nảy vào vị trí, sau đó lắc nhẹ và nhún
    k_in = ease_out_back(t / 0.6)
    y = SPRITE_TOP + (1 - k_in) * 420
    if t > 0.6:
        y += 12 * math.sin(2 * math.pi * 0.8 * t)
    angle = 4 * math.sin(2 * math.pi * 0.5 * t)
    sprite = a["sprite"].rotate(angle, resample=Image.BICUBIC)
    img.paste(sprite, (int(W / 2 - SPRITE / 2), int(y)), sprite)

    d = ImageDraw.Draw(img)

    # 2. Sao lấp lánh quanh nhân vật
    if t > 1.0:
        for i, (sx, sy) in enumerate(SPARKLES):
            age = (t - 1.0 - i * 0.35) % 1.6
            if age < 0.8:
                r = 26 * math.sin(math.pi * age / 0.8)
                if r > 1:
                    cr._star(d, sx, sy, r, cr.GOLD)

    # 3. Tên kênh bật ra
    if t >= 0.5:
        _paste_scaled(img, a["name"], W / 2, NAME_Y, ease_out_back((t - 0.5) / 0.45))

    # 4. Hai nút lần lượt xuất hiện
    if t >= 1.1:
        _paste_scaled(img, a["pill_a"], W / 2, PILL1_Y, ease_out_back((t - 1.1) / 0.35))
    if t >= 1.4:
        _paste_scaled(img, a["pill_b"], W / 2, PILL2_Y, ease_out_back((t - 1.4) / 0.35))

    # 5. Mờ dần về nền kem ở cuối
    fade_start = DURATION - FADE_T
    if t > fade_start:
        alpha = min(1.0, (t - fade_start) / FADE_T)
        img = Image.blend(img.convert("RGB"), a["cream"], alpha)

    return img.convert("RGB").tobytes()


def render(out_path: str = OUT_PATH) -> str:
    a = _load_assets()
    frames = int(round(DURATION * FPS))
    tmp = out_path + ".video.mp4"

    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "18",
           tmp]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(frames):
        proc.stdin.write(compose(a, f / FPS))
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg dựng outro thất bại")

    # Thêm track âm thanh im lặng để ghép được với các đoạn khác trong pipeline
    subprocess.run(
        ["ffmpeg", "-y", "-i", tmp, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
         "-t", f"{DURATION:.3f}", "-shortest", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", out_path],
        check=True)
    os.remove(tmp)
    print(f"Xong: {out_path} ({DURATION}s)")
    return out_path


if __name__ == "__main__":
    import sys
    render(sys.argv[1] if len(sys.argv) > 1 else OUT_PATH)
