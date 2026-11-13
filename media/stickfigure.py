import json
import subprocess
import sys

from PIL import Image, ImageDraw

W, H, FPS = 1080, 1920, 30
SS = 2                        # supersampling: vẽ lớn rồi thu nhỏ để nét mượt
UNIT = 900 * SS               # px cho 1 đơn vị chiều cao người que
LINE = 14 * SS                # độ dày nét
HEAD_R = 0.075                # bán kính đầu (đơn vị chiều cao)
BG = (255, 255, 255)
INK = (25, 25, 25)
HIP_SCREEN = (W / 2, 1150)    # vị trí hông mặc định trên khung hình
TRANS = 0.4                   # thời gian chuyển từ tư thế cũ sang mới (giây)
WALK_STEP = 0.25              # thời gian mỗi bước đi (giây)


def variant(base, **changes):
    d = dict(base)
    d.update({k: tuple(v) for k, v in changes.items()})
    return d


# Tọa độ tính theo đơn vị chiều cao người que, gốc là hông.
# y dương là xuống dưới.
STAND = {
    "hip": (0, 0), "head": (0, -0.47), "neck": (0, -0.35),
    "lElbow": (-0.12, -0.2), "lHand": (-0.14, -0.05),
    "rElbow": (0.12, -0.2), "rHand": (0.14, -0.05),
    "lKnee": (-0.07, 0.25), "lFoot": (-0.09, 0.5),
    "rKnee": (0.07, 0.25), "rFoot": (0.09, 0.5),
}

POSES = {
    "stand": STAND,
    "wave": variant(STAND, rElbow=(0.2, -0.22), rHand=(0.26, -0.42)),
    "point": variant(STAND, lElbow=(-0.2, -0.3), lHand=(-0.38, -0.3)),
    "cheer": variant(
        STAND,
        lElbow=(-0.2, -0.5), lHand=(-0.15, -0.7),
        rElbow=(0.2, -0.5), rHand=(0.15, -0.7),
        lKnee=(-0.12, 0.22), lFoot=(-0.2, 0.42),
        rKnee=(0.12, 0.22), rFoot=(0.2, 0.42),
    ),
    "walk_a": variant(
        STAND,
        lElbow=(0.02, -0.2), lHand=(0.1, -0.1),
        rElbow=(-0.1, -0.2), rHand=(-0.16, -0.1),
        lKnee=(-0.12, 0.22), lFoot=(-0.2, 0.48),
        rKnee=(0.08, 0.25), rFoot=(0.14, 0.46),
    ),
    "walk_b": variant(
        STAND,
        lElbow=(-0.1, -0.2), lHand=(-0.16, -0.1),
        rElbow=(0.02, -0.2), rHand=(0.1, -0.1),
        lKnee=(0.08, 0.25), lFoot=(0.14, 0.46),
        rKnee=(-0.12, 0.22), rFoot=(-0.2, 0.48),
    ),
}


def ease(t):
    return t * t * (3 - 2 * t)


def blend(a, b, k):
    out = {}
    for key in b:
        ax, ay = a.get(key, b[key])
        bx, by = b[key]
        out[key] = (ax + (bx - ax) * k, ay + (by - ay) * k)
    return out


def get_pose(name, t):
    if name == "walk":
        return POSES["walk_a"] if int(t / WALK_STEP) % 2 == 0 else POSES["walk_b"]
    return POSES[name]


def build_timeline(scenes):
    """Trả về list (start, end, scene, offset_x_bắt_đầu_cảnh)."""
    timeline, t, dx = [], 0.0, 0.0
    for s in scenes:
        d = float(s["duration"])
        timeline.append((t, t + d, s, dx))
        t += d
        dx += float(s.get("move_x", 0)) * d
    return timeline


def pose_at(timeline, t):
    for i, (start, end, s, dx0) in enumerate(timeline):
        if t < end or i == len(timeline) - 1:
            tin = max(0.0, min(t - start, end - start))
            cur = get_pose(s["pose"], tin)
            if i > 0 and tin < TRANS:
                ps, pe, pscene, _ = timeline[i - 1]
                prev = get_pose(pscene["pose"], pe - ps)
                cur = blend(prev, cur, ease(tin / TRANS))
            offset = dx0 + float(s.get("move_x", 0)) * tin
            return cur, offset
    return POSES["stand"], 0.0


def draw_face(d, hc, r, mouth=0.0, face="happy"):
    """Vẽ mắt và miệng. hc: tâm đầu, r: bán kính đầu (đều tính theo px đã nhân SS)."""
    ex, ey = r * 0.35, -r * 0.12
    er = r * (0.12 if face == "surprised" else 0.09)
    for sx in (-1, 1):
        cx, cy = hc[0] + sx * ex, hc[1] + ey
        d.ellipse([cx - er, cy - er, cx + er, cy + er], fill=INK)

    mx, my = hc[0], hc[1] + r * 0.38
    mw = r * 0.5
    if mouth > 0.08:                              # đang nói: miệng mở theo mouth
        mh = r * 0.42 * mouth
        d.ellipse([mx - mw * 0.4, my - mh / 2, mx + mw * 0.4, my + mh / 2], fill=INK)
    elif face == "sad":
        d.arc([mx - mw / 2, my - mw / 3, mx + mw / 2, my + mw / 3],
              start=200, end=340, fill=INK, width=LINE // 2)
    elif face == "surprised":
        d.ellipse([mx - mw * 0.2, my - mw * 0.2, mx + mw * 0.2, my + mw * 0.2], fill=INK)
    else:                                         # happy
        d.arc([mx - mw / 2, my - mw / 3, mx + mw / 2, my + mw / 3],
              start=20, end=160, fill=INK, width=LINE // 2)


def draw_frame(pose, offset_x, hip_screen=None, bg=BG, mouth=0.0, face="happy"):
    img = Image.new("RGB", (W * SS, H * SS), bg)
    d = ImageDraw.Draw(img)
    hs = hip_screen or HIP_SCREEN
    hx, hy = pose["hip"]
    hip = (hs[0] * SS + (hx + offset_x) * UNIT,
           hs[1] * SS + hy * UNIT)

    def P(name):
        x, y = pose[name]
        return (hip[0] + x * UNIT, hip[1] + y * UNIT)

    neck = P("neck")
    segments = [
        (hip, neck),
        (neck, P("lElbow")), (P("lElbow"), P("lHand")),
        (neck, P("rElbow")), (P("rElbow"), P("rHand")),
        (hip, P("lKnee")), (P("lKnee"), P("lFoot")),
        (hip, P("rKnee")), (P("rKnee"), P("rFoot")),
    ]
    for a, b in segments:
        d.line([a, b], fill=INK, width=LINE)
        for x, y in (a, b):
            r = LINE / 2
            d.ellipse([x - r, y - r, x + r, y + r], fill=INK)

    hc = P("head")
    r = HEAD_R * UNIT
    d.ellipse([hc[0] - r, hc[1] - r, hc[0] + r, hc[1] + r],
              outline=INK, width=LINE)
    draw_face(d, hc, r, mouth, face)

    return img.resize((W, H), Image.LANCZOS)


def render(scenes, out_path):
    timeline = build_timeline(scenes)
    total = timeline[-1][1]
    frames = int(round(total * FPS))

    cmd = [
        "ffmpeg", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-preset", "medium", "-crf", "20",
        out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(frames):
        pose, offset = pose_at(timeline, f / FPS)
        proc.stdin.write(draw_frame(pose, offset).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg render stickfigure thất bại")
    print(f"Xong: {out_path} ({total:.1f}s, {frames} khung hình)")


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        scenes = json.load(f)["scenes"]
    render(scenes, sys.argv[2])
