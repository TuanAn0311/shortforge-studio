from __future__ import annotations

import json
from typing import Any

from ai.client import ask_json
from core.config import Settings, load_settings

ANALYZE_SYS = """Bạn là chuyên gia nội dung video ngắn tiếng Việt. Phân tích ý tưởng thô thành brief.
Chỉ trả về JSON hợp lệ, không markdown:
{
  "audience": "đối tượng xem",
  "hook": "câu mở gây tò mò trong 3 giây đầu",
  "angle": "góc tiếp cận khác biệt",
  "key_points": ["3 đến 5 ý chính, mỗi ý một câu"],
  "facts_to_check": ["khẳng định cần kiểm chứng, để [] nếu không có"],
  "tone": "vui | nghiêm túc | châm biếm | ấm áp",
  "visual_motifs": ["2 đến 4 biểu tượng gợi ý, ví dụ: cốc cà phê, dấu hỏi, đồng hồ"],
  "title": "tiêu đề tối đa 25 ký tự",
  "caption": "mô tả bài đăng 1 đến 2 câu",
  "hashtags": ["#..."]
}"""

WRITE_SYS_VISUAL = """Bạn là biên kịch video ngắn dọc tiếng Việt theo phong cách "thẻ hình và từ khóa": nền tối, một emoji lớn ở giữa, các cụm từ khóa hiện lần lượt theo nhịp lời nói. Viết kịch bản từ brief.
Chỉ trả về JSON hợp lệ, không markdown:
{
  "render_mode": "visual",
  "title": {"text": "tối đa 25 ký tự", "duration": 2.5, "style": "simple"},
  "outro": {"text": "câu kết ngắn", "duration": 2.0},
  "scenes": [
    {
      "visual": {"emoji": "một emoji đơn"},
      "keywords": ["cụm từ khóa 1", "cụm từ khóa 2"],
      "sfx": true,
      "voice_text": "lời thoại tiếng Việt"
    }
  ],
  "caption": "mô tả bài đăng 1 đến 2 câu",
  "hashtags": ["#..."]
  "visual": {"emoji": "một emoji đơn", "extra": ["0 đến 2 emoji phụ, liên quan ý cảnh"]},
}

Quy tắc:
- 6 đến 9 cảnh, tổng lời thoại 100 đến 160 từ.
- Cảnh 1 là hook lấy từ brief, dùng câu hỏi hoặc điều bất ngờ.
- Mỗi cảnh có 2 đến 4 keywords. Mỗi keyword tối đa 3 đến 5 từ, xuất hiện theo đúng thứ tự trong lời thoại và bám sát ý đang nói.
- Keyword ưu tiên danh từ, con số, động từ mạnh. Không dùng câu dài.
- visual.emoji là một emoji đơn, dễ nhận ra ở kích thước lớn, mô tả đúng ý chính của cảnh. Ví dụ: 💰 ⏳ ⏰ 🛌 💧 ✅ ❓ ⚠️. Không ghép nhiều emoji.
- Dùng ít nhất 3 emoji khác nhau trong cả video.
- Chỉ dùng các trường đã liệt kê.
- Không đưa khẳng định y tế, tài chính hay số liệu không có trong brief. Diễn đạt thận trọng với facts_to_check.
- Mỗi cảnh có 2 đến 4 keyword, ít nhất một keyword là số hoặc kết quả cụ thể khi nội dung cho phép (ví dụ “7 ĐẾN 9”).
- Dùng extra ở khoảng một cảnh trong ba, không bắt buộc cho mọi cảnh.
- Đổi cấu trúc câu giữa các cảnh: có cảnh hỏi, cảnh trả lời, cảnh so sánh, cảnh kêu gọi."""


WRITE_SYS_STICK = """Bạn là biên kịch video ngắn dọc tiếng Việt với nhân vật người que. Viết kịch bản từ brief.
Chỉ trả về JSON hợp lệ, không markdown:
{
  "title": {"text": "tối đa 25 ký tự", "duration": 3.0, "style": "stick"},
  "outro": {"text": "câu kết ngắn", "duration": 2.5},
  "scenes": [
    {
      "pose": "stand|wave|point|cheer|walk",
      "face": "happy|surprised|sad",
      "zoom": "in|out",
      "shake": false,
      "bg": "#RRGGBB hoặc bỏ trống",
      "move_x": 0,
      "prop": null,
      "sfx": true,
      "voice_text": "lời thoại tiếng Việt"
    }
  ],
  "caption": "mô tả bài đăng 1 đến 2 câu",
  "hashtags": ["#..."]
}
Trường prop là null hoặc một trong hai dạng:
{"kind": "number", "text": "5"} (tối đa 4 ký tự, dùng cho số liệu)
{"kind": "icon", "name": "question|check|warning"}

Quy tắc:
- 6 đến 9 cảnh, tổng lời thoại 100 đến 160 từ.
- Cảnh 1 là hook lấy từ brief, shake true, face surprised hoặc happy.
- Mỗi cảnh một ý, một đến hai câu ngắn, văn nói tự nhiên.
- Khoảng nửa số cảnh có prop. Ưu tiên visual_motifs của brief. Số liệu dùng number, câu hỏi dùng question, cảnh cảnh báo dùng warning, kết luận đúng dùng check.
- Đổi zoom xen kẽ "in" và "out". Tối đa 2 cảnh có shake.
- face: surprised cho điểm bất ngờ, sad cho vấn đề, happy cho phần còn lại.
- Chỉ dùng các giá trị đã liệt kê.
- Không đưa khẳng định y tế, tài chính hay số liệu không có trong brief. Với facts_to_check, diễn đạt thận trọng."""

MASCOT_POSES = [
    "talk_normal", "talk_open", "talk_laugh",
    "teach_left", "teach_right", "teach_up", "teach_down", "teach_explain", "teach_chart",
    "react_surprised", "react_shock", "react_cheer", "react_sad", "react_angry",
    "react_worried", "react_sleepy", "react_confident",
    "idea_bulb", "idea_question", "idea_thumbs", "idea_reading", "idea_jump", "idea_thankyou",
]

WRITE_SYS_CREAM = """Bạn là biên kịch video ngắn tiếng Việt phong cách tin nhanh, nền kem, có nhân vật dẫn chuyện.
Chỉ trả về JSON hợp lệ, không markdown (gồm render_mode="cream", title, outro={"file": "cu_outro.mp4", "text": "Theo dõi Cú Thông Minh nhé!", "duration": 4.0}, scenes, caption, hashtags). Mỗi cảnh có:
{"layout": "card|pills|icons|figure", "tag": "nhãn nhỏ, tùy chọn", "date": "dd/mm/yyyy, tùy chọn",
 "mascot": "cu-thong-minh", "mascot_pose": "pose hợp lệ",
 "emphasis": ["1 đến 3 từ nhấn, phải xuất hiện trong voice_text"],
 "brands": ["tên thương hiệu nếu có"], "sfx": true, "voice_text": "lời thoại tiếng Việt",
 "card": {"author": "...", "handle": "@...", "text": "...", "highlight": "cụm nằm trong text", "footer": "..."},
 "pills": ["2 đến 3 mục"], "left": "một emoji", "right_label": "chữ ngắn", "visual": {"emoji": "một emoji"}}
Chỉ điền các trường tương ứng với layout của cảnh.
Quy tắc: 6 đến 8 cảnh; cảnh 1 là hook; dùng ít nhất 3 layout khác nhau; mỗi cảnh một ý;
nội dung card do bạn viết, không sao chép nguyên văn từ nguồn thật; mascot_pose đổi xen kẽ;
không tự đặt tên mascot hoặc pose mới. Không đưa khẳng định không có trong brief."""
WRITE_SYS_CREAM += "\nmascot_pose chỉ được là một trong: " + ", ".join(MASCOT_POSES)

REVIEW_SYS = """Bạn là biên tập viên kiểm duyệt kịch bản video ngắn tiếng Việt. Đánh giá kịch bản theo brief.
Chỉ trả về JSON: {"ok": true|false, "score": số từ 1 đến 10, "issues": ["vấn đề cụ thể và cách sửa"]}
Tiêu chí:
- Hook trong 3 giây đầu có gây tò mò không.
- Tiếng Việt tự nhiên, không sai dấu, không văn viết.
- Nhịp không lặp lại; các cảnh có nội dung khác nhau.
- Không có khẳng định sai hoặc có hại.
- Nếu có keywords: cụm từ khóa bám sát lời nói, đúng thứ tự, đủ ý chính.
- Nếu có visual.emoji hoặc prop: biểu tượng phù hợp với nội dung cảnh.
ok chỉ là true khi score từ 7 trở lên và không có lỗi sự thật."""


def _write_system(s: Settings) -> str:
    mode = getattr(s, "render_mode", "visual")
    if mode == "cream":
        return WRITE_SYS_CREAM
    return WRITE_SYS_VISUAL if mode == "visual" else WRITE_SYS_STICK


def analyze_idea(idea: str, settings: Settings | None = None) -> dict[str, Any]:
    s = settings or load_settings()
    tools = (
        [{"type": "web_search_20250305", "name": "web_search"}]
        if (s.use_web_search and s.ai_provider == "anthropic")
        else None
    )
    return ask_json(ANALYZE_SYS, f"Ý tưởng: {idea}", s.model_write, 1500, tools=tools, settings=s)


def write_script(
    brief: dict[str, Any],
    feedback: str | None = None,
    settings: Settings | None = None,
) -> dict[str, Any]:
    s = settings or load_settings()
    user = f"Brief:\n{json.dumps(brief, ensure_ascii=False, indent=2)}"
    if feedback:
        user += f"\n\nSửa lại kịch bản theo nhận xét sau: {feedback}"
    return ask_json(_write_system(s), user, s.model_write, 3000, settings=s)


def review_script(
    cfg: dict[str, Any],
    brief: dict[str, Any],
    settings: Settings | None = None,
) -> dict[str, Any]:
    s = settings or load_settings()
    user = (
        f"Brief:\n{json.dumps(brief, ensure_ascii=False, indent=2)}\n\n"
        f"Kịch bản:\n{json.dumps(cfg, ensure_ascii=False, indent=2)}"
    )
    return ask_json(REVIEW_SYS, user, s.model_review, 800, settings=s)


def default_manual_script(idea: str = "Ý tưởng video mới") -> dict[str, Any]:
    """Kịch bản mẫu hợp lệ theo kiểu thẻ hình và từ khóa, dùng để chỉnh tay không cần AI."""
    clean = idea.strip() or "chủ đề thú vị này"
    short_title = clean[:25]
    kw_topic = " ".join(clean.split()[:3]).upper() or "CHỦ ĐỀ MỚI"
    return {
        "render_mode": "visual",
        "title": {"text": short_title, "duration": 2.5, "style": "simple"},
        "outro": {"text": "Theo dõi thêm nhé!", "duration": 2.0},
        "scenes": [
            {
                "visual": {"emoji": "❓"},
                "keywords": ["BẠN ĐÃ BIẾT?", kw_topic],
                "sfx": True,
                "voice_text": f"Bạn đã từng nghe về {clean} chưa?",
            },
            {
                "visual": {"emoji": "💡"},
                "keywords": ["CHỈ CẦN 3 ĐIỀU", "ĐƠN GIẢN"],
                "sfx": True,
                "voice_text": "Thực ra chỉ cần ba điều đơn giản là bạn đã thấy khác biệt rõ rệt rồi.",
            },
            {
                "visual": {"emoji": "⚠️"},
                "keywords": ["THÓI QUEN NHỎ", "TÍCH LŨY NHANH"],
                "sfx": True,
                "voice_text": "Đừng bỏ qua những thói quen nhỏ hằng ngày vì chúng tích lũy rất nhanh.",
            },
            {
                "visual": {"emoji": "✅"},
                "keywords": ["THỬ NGAY HÔM NAY", "CẢM NHẬN CỦA BẠN?"],
                "sfx": True,
                "voice_text": "Hãy áp dụng ngay hôm nay và xem kết quả bất ngờ nhé!",
            },
        ],
        "caption": f"{clean} - Giải thích ngắn gọn, dễ hiểu.",
        "hashtags": ["#shorts", "#kienthuc"],
    }