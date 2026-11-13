import os
import subprocess
import textwrap

from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
BG = (255, 255, 255)
INK = (25, 25, 25)
TITLE_SIZE = 120     # cỡ chữ tiêu đề (px)
WRAP = 15            # số ký tự tối đa mỗi dòng
IN_T = 0.6           # thời gian hiện chữ (giây)
OUT_T = 0.35         # thời gian mờ dần cuối đoạn (giây)
TITLE_Y = 0.42       # vị trí dọc của tiêu đề (tỉ lệ chiều cao)

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\arialbd.ttf",                          # Windows
    r"C:\Windows\Fonts\segoeui.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",      # macOS
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",   # Linux
]


def load_font(size):
    size = max(12, int(size))
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    raise RuntimeError("Không tìm thấy font, hãy sửa FONT_CANDIDATES trong media/intro.py")


def ease(t):
    return t * t * (3 - 2 * t)


def ink_at(alpha):
    """Pha màu chữ với nền trắng theo độ hiện (0 = ẩn, 1 = hiện rõ)."""
    alpha = min(max(alpha, 0.0), 1.0)
    return tuple(int(255 + (c - 255) * alpha) for c in INK)


def draw_frame(lines, t, duration):
    p = min(t / IN_T, 1.0)
    e = ease(p)
    fade = min(1.0, max(0.0, (duration - t) / OUT_T))
    alpha = e * fade
    base_size = TITLE_SIZE if len(lines) <= 2 else max(72, int(TITLE_SIZE * 2.4 / len(lines)))
    font = load_font(int(base_size * (0.85 + 0.15 * e)))

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    text = "\n".join(lines)
    if text:
        bbox = d.multiline_textbbox((0, 0), text, font=font, align="center", spacing=20)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        x = (W - tw) / 2 - bbox[0]
        y = H * TITLE_Y - th / 2 - bbox[1]
        d.multiline_text((x, y), text, font=font, fill=ink_at(alpha),
                         align="center", spacing=20)
    else:
        th = 0

    bar_w = int(360 * e)
    bar_y = int(H * TITLE_Y + th / 2 + 40)
    d.rectangle([W / 2 - bar_w / 2, bar_y, W / 2 + bar_w / 2, bar_y + 10],
                fill=ink_at(alpha))
    return img


def make_intro(title, path, duration=2.5, frame_fn=None):
    """Tạo video mở đầu (không tiếng). frame_fn(lines, t, duration) trả về một khung hình."""
    duration = max(float(duration or 0), 1.0 / FPS)
    lines = textwrap.wrap(title, WRAP) if title else []
    total = max(1, int(round(duration * FPS)))
    raw = str(path) + ".raw.mp4"
    render_frame = frame_fn or draw_frame

    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium",
           "-crf", "20", raw]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in range(total):
            proc.stdin.write(render_frame(lines, f / FPS, duration).tobytes())
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg tạo video thô thất bại")

        subprocess.run(
            ["ffmpeg", "-y", "-i", raw, "-f", "lavfi",
             "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{duration:.3f}", "-shortest",
             "-c:v", "copy", "-c:a", "aac", str(path)],
            check=True, capture_output=True)
    finally:
        if os.path.exists(raw):
            try:
                os.remove(raw)
            except OSError:
                pass
