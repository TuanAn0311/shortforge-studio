# 03. Cấu trúc kịch bản JSON (`script.json`)

Tài liệu này giúp bạn tự soạn hoặc chỉnh sửa nhiều file kịch bản JSON để dùng với chức năng **Nhiều Script (JSON)** hoặc trình sửa **JSON thô**.

---

## 1. Cấu trúc tổng quát

```json
{
  "render_mode": "cream",
  "title": {
    "text": "Tiêu đề tối đa 60 ký tự",
    "duration": 2.5,
    "style": "simple"
  },
  "outro": {
    "file": "cu_outro.mp4",
    "text": "Theo dõi Cú Thông Minh nhé!",
    "duration": 4.0
  },
  "music": {
    "file": "music/ten-nhac.mp3"
  },
  "scenes": [ ... ],
  "caption": "Mô tả bài đăng",
  "hashtags": ["#shorts", "#cuthongminh"]
}
```

### Lưu ý các trường chung
- `render_mode`: `"cream"` | `"visual"` | `"stick"`. Nếu bỏ trống sẽ lấy theo cấu hình mặc định của hệ thống.
- `title.text`: Tối đa **60 ký tự**. Đặt `duration: 0` (hoặc bỏ trống `text`) nếu muốn bỏ qua đoạn mở đầu.
- `title.style`: `"hook"` (nền vàng tia sáng xoay, chữ đập vào + rung + mascot + emoji), `"simple"` (chữ tối giản) hoặc `"stick"` (người que đi vào & nhảy). Nếu dùng `"hook"`, có thể thêm `"emojis": ["😩", "⏳"]` và `"mascot_pose": "react_surprised"`.
- `outro`:
  - Nếu có `"file": "cu_outro.mp4"` (và file tồn tại), pipeline sẽ ghép video outro này vào cuối.
  - Nếu đặt `"duration": 0` (và không chỉ định `file`), hệ thống tự bỏ qua đoạn kết.
- `music`: Tùy chọn. Bỏ qua trường này để hệ thống chọn ngẫu nhiên trong `music/`.
- `scenes`: Danh sách ít nhất **1 cảnh**; mỗi cảnh bắt buộc có `voice_text` (không rỗng).

---

## 2. Chế độ `cream` (Nền kem + Mascot Cú Thông Minh)

Hỗ trợ 4 `layout`: `"figure"`, `"card"`, `"pills"`, `"icons"`. Nếu thiếu `mascot` hoặc `mascot_pose`, hệ thống tự mặc định là `"cu-thong-minh"` và `"talk_normal"`.

### Ví dụ mẫu `cream`

```json
{
  "render_mode": "cream",
  "title": { "text": "Ngủ trưa 20 phút", "duration": 2.5, "style": "simple" },
  "outro": { "file": "cu_outro.mp4", "text": "Theo dõi Cú Thông Minh nhé!", "duration": 4.0 },
  "scenes": [
    {
      "layout": "figure",
      "tag": "Mẹo hay",
      "mascot": "cu-thong-minh",
      "mascot_pose": "react_surprised",
      "visual": { "emoji": "🤯" },
      "emphasis": ["20 phút"],
      "sfx": true,
      "voice_text": "Bạn có biết ngủ trưa đúng 20 phút giúp đầu óc tỉnh táo hơn hẳn không?"
    },
    {
      "layout": "card",
      "mascot": "cu-thong-minh",
      "mascot_pose": "teach_chart",
      "card": {
        "author": "Cú Thông Minh",
        "handle": "@cuthongminh",
        "text": "Ngủ quá 30 phút dễ rơi vào ngủ sâu gây uể oải.",
        "highlight": "quá 30 phút",
        "footer": "Ghi chú nhanh"
      },
      "emphasis": ["ngủ sâu"],
      "sfx": true,
      "voice_text": "Nếu ngủ quá 30 phút, cơ thể bước vào ngủ sâu nên lúc dậy rất dễ uể oải."
    },
    {
      "layout": "pills",
      "mascot": "cu-thong-minh",
      "mascot_pose": "idea_bulb",
      "pills": ["ĐẶT BÁO THỨC", "20 PHÚT", "TỈNH TÁO"],
      "emphasis": ["báo thức"],
      "sfx": true,
      "voice_text": "Hãy đặt báo thức 20 phút ngay trước khi chợp mắt nhé."
    },
    {
      "layout": "icons",
      "mascot": "cu-thong-minh",
      "mascot_pose": "idea_thumbs",
      "left": "☕",
      "right_label": "TỈNH TÁO",
      "emphasis": ["hiệu quả"],
      "sfx": true,
      "voice_text": "Cách này hiệu quả và nhẹ nhàng hơn uống cà phê buổi chiều."
    }
  ],
  "caption": "Bí quyết ngủ trưa đúng cách giúp tỉnh táo cả buổi chiều.",
  "hashtags": ["#shorts", "#cuthongminh"]
}
```

### Các `layout` thông tin mới cho chế độ `cream`
Mọi layout dưới đây đều hỗ trợ thêm `"accent": "orange|green|gold|blue|purple"`:
- `bignum`: `"big"`, `"unit"`, `"caption"` (một con số / thời gian nổi bật)
- `bars`: `"bars": [["Nhãn", giá_trị], ...]`, `"unit"` (tùy chọn) (so sánh 2–4 cột số liệu)
- `steps`: `"steps": ["Bước 1", "Bước 2", ...]` (quy trình 3–4 bước)
- `compare`: `"left": {"title": "...", "items": [...]}`, `"right": {"title": "...", "items": [...]}` (so sánh 2 cột đối lập)
- `checklist`: `"checks": ["Việc 1", "Việc 2", ...]` (danh sách 3–4 việc cần làm)
- `quote`: `"quote": "..."`, `"who": "..."` (nhận định cần nhấn mạnh trong bong bóng lời nói)
- `timeline`: `"items": [{"when": "...", "text": "..."}]` (tối đa 4 mốc thời gian)
- `ranking`: `"items": [...]`, `"reveal": "top|bottom"` (xếp hạng tối đa 4 mục)
- `progress`: `"value"` (`0..100`), `"label"`, `"variant": "bar|ring"` (tỉ lệ phần trăm)
- `grid`: `"cells": [{"big": "...", "small": "..."}]` (2–4 ô ngắn)
- `versus`: `"a"`, `"b"` (hai khái niệm đối đầu)
- `myth`: `"rows": [{"myth": "...", "fact": "..."}]` (tối đa 3 cặp hiểu lầm – sự thật)
- `question`: `"question"`, `"answer"` (đặt câu hỏi rồi trả lời)
- `bubble`: `"text"` (Cú trò chuyện trực tiếp với người xem)
- `highlight`: `"text"`, `"mark"` (câu lớn có cụm từ được tô sáng)

### Danh sách `mascot_pose` hợp lệ
- Nhóm nói/dẫn: `talk_normal`, `talk_open`, `talk_laugh`
- Nhóm giảng giải: `teach_left`, `teach_right`, `teach_up`, `teach_down`, `teach_explain`, `teach_chart`
- Nhóm biểu cảm: `react_surprised`, `react_shock`, `react_cheer`, `react_sad`, `react_angry`, `react_worried`, `react_sleepy`, `react_confident`
- Nhóm ý tưởng/kết: `idea_bulb`, `idea_question`, `idea_thumbs`, `idea_reading`, `idea_jump`, `idea_thankyou`

---

## 3. Chế độ `visual` (Nền tối + Emoji lớn + Từ khóa)

```json
{
  "render_mode": "visual",
  "title": { "text": "3 thói quen sáng", "duration": 2.5, "style": "simple" },
  "outro": { "text": "Theo dõi thêm nhé!", "duration": 2.0 },
  "scenes": [
    {
      "visual": { "emoji": "💧", "extra": ["☀️"] },
      "keywords": ["UỐNG NƯỚC", "NGAY KHI DẬY"],
      "sfx": true,
      "voice_text": "Việc đầu tiên khi thức dậy là uống một cốc nước ấm."
    }
  ]
}
```

- Mỗi cảnh bắt buộc có `visual.emoji` (1 emoji đơn) và `keywords` (1 đến 4 cụm từ khóa ngắn, tối đa 3 từ/cụm).

---

## 4. Chế độ `stick` (Nhân vật người que)

```json
{
  "render_mode": "stick",
  "title": { "text": "Mẹo tập trung", "duration": 3.0, "style": "stick" },
  "outro": { "text": "Theo dõi thêm nhé!", "duration": 2.5 },
  "scenes": [
    {
      "pose": "wave",
      "face": "surprised",
      "zoom": "in",
      "shake": true,
      "bg": "#FFF4E0",
      "move_x": 0,
      "prop": { "kind": "icon", "name": "question" },
      "sfx": true,
      "voice_text": "Vì sao bạn học mãi mà vẫn nhanh quên?"
    }
  ]
}
```

- `pose`: `"stand" | "wave" | "point" | "cheer" | "walk"` (`move_x` áp dụng khi `pose == "walk"`).
- `face`: `"happy" | "surprised" | "sad"`.
- `zoom`: `"in" | "out"`.
- `prop`: `null`, `{"kind": "number", "text": "3"}` (tối đa 4 ký tự), hoặc `{"kind": "icon", "name": "question" | "check" | "warning"}`.

---

## 5. Nhập mảng nhiều Script cùng lúc

Khi dùng **+ Hàng loạt → Nhiều Script (JSON)**, bạn có thể bỏ nhiều kịch bản vào chung một mảng để nạp một lần:

```json
[
  {
    "idea": "Video số 1 - Ngủ trưa",
    "script": { "render_mode": "cream", "title": { "text": "Ngủ trưa", "duration": 2.5 }, "scenes": [ ... ] }
  },
  {
    "render_mode": "cream",
    "title": { "text": "Video số 2", "duration": 2.5 },
    "scenes": [ ... ]
  }
]
```

*(Bạn có thể bọc bằng `{"idea": "...", "script": {...}}` hoặc đưa thẳng object kịch bản vào mảng — hệ thống sẽ tự lấy `title.text` làm tên job.)*
