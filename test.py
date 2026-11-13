import json
from pathlib import Path
from PIL import Image, ImageFilter

SRC = Path("assets/mascots/cu-thong-minh/poses")
DST = Path("assets/mascots/cu-thong-minh/poses_norm")
CANVAS = 540          # kích thước canvas vuông, khớp với renderer
TARGET_H = 480        # chiều cao nhân vật trên canvas
DESC = {
    "talk_normal": "nói bình thường", "talk_open": "đang nói", "talk_laugh": "cười",
    "teach_left": "chỉ trái", "teach_right": "chỉ phải", "teach_up": "chỉ lên",
    "teach_down": "chỉ xuống", "teach_explain": "giải thích", "teach_chart": "thuyết trình, chỉ biểu đồ",
    "react_surprised": "bất ngờ", "react_shock": "sốc", "react_cheer": "phấn khích",
    "react_sad": "buồn", "react_angry": "tức giận", "react_worried": "lo lắng",
    "react_sleepy": "buồn ngủ", "react_confident": "tự tin",
    "idea_bulb": "có ý tưởng", "idea_question": "đặt câu hỏi", "idea_thumbs": "giơ ngón cái",
    "idea_reading": "đọc sách", "idea_jump": "nhảy vui", "idea_thankyou": "cảm ơn",
}

DST.mkdir(parents=True, exist_ok=True)
meta = {"name": "Cú Thông Minh", "canvas": CANVAS, "poses": {}}

for p in sorted(SRC.glob("*.png")):
    im = Image.open(p).convert("RGBA")
    scale = TARGET_H / im.height
    w, h = round(im.width * scale), TARGET_H
    im = im.resize((w, h), Image.LANCZOS)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))

    canvas = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    x = (CANVAS - w) // 2
    y = CANVAS - h - 10          # căn chân nằm sát đáy, chừa 10px
    canvas.paste(im, (x, y), im)
    canvas.save(DST / p.name)

    meta["poses"][p.stem] = DESC.get(p.stem, p.stem)

(DST.parent / "meta.json").write_text(
    json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Đã chuẩn hóa {len(meta['poses'])} tư thế vào {DST}")