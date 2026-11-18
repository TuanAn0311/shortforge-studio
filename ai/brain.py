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
  "title": "tiêu đề ngắn tối đa 60 ký tự",
  "caption": "mô tả bài đăng 1 đến 2 câu",
  "hashtags": ["#..."]
}"""

WRITE_SYS_VISUAL = """Bạn là biên kịch video ngắn dọc tiếng Việt theo phong cách "thẻ hình và từ khóa": nền tối, một emoji lớn ở giữa, các cụm từ khóa hiện lần lượt theo nhịp lời nói. Viết kịch bản từ brief.
Chỉ trả về JSON hợp lệ, không markdown:
{
  "render_mode": "visual",
  "title": {"text": "tối đa 60 ký tự", "duration": 2.5, "style": "simple"},
  "outro": {"text": "câu kết ngắn", "duration": 2.0},
  "scenes": [
    {
      "visual": {"emoji": "một emoji đơn", "extra": ["emoji phụ tùy chọn"]},
      "keywords": ["cụm từ khóa 1", "cụm từ khóa 2"],
      "sfx": true,
      "voice_text": "lời thoại tiếng Việt"
    }
  ],
  "caption": "mô tả bài đăng 1 đến 2 câu",
  "hashtags": ["#..."]
}

Quy tắc:
- 6 đến 9 cảnh, tổng lời thoại 100 đến 160 từ.
- Mỗi cảnh có 2 đến 4 keywords. Mỗi keyword tối đa 3 từ, xuất hiện theo đúng thứ tự trong lời thoại và bám sát ý đang nói.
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
  "title": {"text": "tối đa 60 ký tự", "duration": 3.0, "style": "stick"},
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
- Cảnh 1 lấy tình huống từ brief, face sad hoặc surprised; không bắt buộc shake.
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
Chỉ trả về JSON hợp lệ, không markdown (gồm render_mode="cream", title={"text": "tối đa 60 ký tự", "duration": 2.5, "style": "hook", "emojis": ["1 đến 2 emoji liên quan chủ đề"], "mascot_pose": "react_surprised hoặc idea_jump"}, outro={"file": "cu_outro.mp4", "text": "Theo dõi Cú Thông Minh nhé!", "duration": 4.0}, scenes, caption, hashtags). Mỗi cảnh có:
{"layout": "bignum|bars|steps|compare|checklist|quote|timeline|ranking|progress|grid|versus|myth|question|bubble|highlight|card|pills|icons|figure",
 "accent": "orange|green|gold|blue|purple (tùy chọn)", "tag": "nhãn nhỏ, tùy chọn", "date": "dd/mm/yyyy, tùy chọn",
 "mascot": "cu-thong-minh", "mascot_pose": "pose hợp lệ",
 "emphasis": ["1 đến 3 từ nhấn, phải xuất hiện trong voice_text"],
 "brands": ["tên thương hiệu nếu có"], "sfx": true, "voice_text": "lời thoại tiếng Việt",
 "big": 80, "unit": "% hoặc ngày/phút", "caption": "giải thích ngắn dưới số lớn (layout=bignum)",
 "bars": [["Nhãn A", 30], ["Nhãn B", 75]],
 "steps": ["Bước 1 ngắn gọn", "Bước 2", "Bước 3"],
 "left": {"title": "Cách A", "items": ["ý 1", "ý 2"]}, "right": {"title": "Cách B", "items": ["ý 1", "ý 2"]},
 "checks": ["Việc cần làm 1", "Việc cần làm 2", "Việc cần làm 3"],
 "quote": "Một câu nhận định đắt giá ngắn gọn", "who": "Cú Thông Minh hoặc tên nguồn",
 "card": {"author": "...", "handle": "@...", "text": "...", "highlight": "cụm nằm trong text", "footer": "..."},
 "pills": ["2 đến 3 mục"], "left_emoji": "một emoji (hoặc key left cho layout=icons)", "right_label": "chữ ngắn", "visual": {"emoji": "một emoji"}}
Chỉ điền các trường tương ứng với layout của cảnh.
Chọn layout theo loại thông tin:
- bignum: một con số/tỷ lệ/thời gian đáng nhớ (big, unit, caption).
- bars: so sánh số liệu giữa 2 đến 4 nhóm (bars, unit tùy chọn).
- steps: quy trình có thứ tự 3 đến 4 bước (steps).
- compare: so sánh ưu nhược điểm 2 cột đối lập (left, right).
- checklist: liệt kê 3 đến 4 việc cần làm (checks).
- quote: một nhận định/triết lý cần nhấn mạnh (quote, who).
- timeline: các mốc thời gian hoặc diễn tiến. items: [{"when": "...", "text": "..."}], tối đa 4.
- ranking: xếp hạng. items: ["...", ...], tối đa 4. reveal: "top" hoặc "bottom".
- progress: một tỉ lệ phần trăm (0 đến 100). value, label, variant: "bar" hoặc "ring".
- grid: 2 đến 4 ý ngắn. cells: [{"big": "...", "small": "..."}].
- versus: hai khái niệm đối đầu. a, b (mỗi bên tối đa 3 từ).
- myth: hiểu lầm và sự thật. rows: [{"myth": "...", "fact": "..."}], tối đa 3 cặp, mỗi câu một dòng.
- question: đặt câu hỏi rồi trả lời. question, answer.
- bubble: Cú nói chuyện trực tiếp với người xem. text, tối đa 30 từ.
- highlight: một câu lớn có một từ được đánh dấu. text, mark (từ phải nằm nguyên trong text).
- figure và icons chỉ dùng để chuyển cảnh hoặc nhấn cảm xúc (tối đa ~30% số cảnh).
Mọi layout đều có thể thêm accent: orange, green, gold, blue, purple.
Chọn layout khác nhau cho các cảnh liền kề. Dùng ít nhất 5 layout khác nhau trong video.
Quy tắc chung: 6 đến 8 cảnh; mỗi cảnh một ý;
nội dung card do bạn viết, không sao chép nguyên văn từ nguồn thật;
không tự đặt tên mascot hoặc pose mới. Không đưa khẳng định không có trong brief."""
WRITE_SYS_CREAM += """
Bổ sung layout hợp lệ:
- cycle: nodes gồm 2–4 nhãn ngắn, center tùy chọn. Vòng lặp hoặc chuỗi nhân quả.
- stack: tiers gồm 2–4 tầng, mục đầu là tầng dưới cùng, mỗi nhãn ngắn.
- calendar: marked là mảng chỉ số nguyên từ 0; days tùy chọn gồm 1–7 nhãn, mặc định T2 đến CN; label tùy chọn.
- typewriter: text không rỗng, tối đa 80 ký tự, gõ dần theo thời lượng lời thoại.
- chapter: chapter là nhãn phần, title không rỗng tối đa 40 ký tự; chỉ dùng khi video có nhiều phần.
Ưu tiên min(7, số cảnh) layout khác nhau nếu phù hợp nội dung, không dùng một layout quá hai lần.
"""
CONTENT_PRINCIPLES = """
Nguyên tắc nội dung:
- Cảnh 1 mô tả khoảnh khắc cụ thể người xem từng trải qua, không định nghĩa hoặc chào hỏi: ví dụ mở điện thoại lúc khuya, nhìn số dư sau ngày lương.
- Hành trình từ băn khoăn đến hiểu ra rồi có hướng hành động. Không chẩn đoán hoặc đưa liều lượng; không thêm con số không có nguồn.
- Có đúng một câu nhớ được không quá 12 từ, nằm nguyên văn trong voice_text của chính cảnh đó.
- Cảnh cuối mở bằng việc cụ thể làm trong 24 giờ với mốc rõ như tối nay, sáng mai, trước khi ngủ; câu hỏi tương tác chỉ đứng sau, không chỉ kết bằng lời mời comment.
- Mục tiêu 40–50 giây, tuyệt đối tối đa 60 giây kể cả intro/outro; chủ đề tâm lý/cảm xúc ưu tiên ngắn. Cắt checklist/timeline phụ trước khi cắt khoảnh khắc cảm xúc.
- Chỉ dùng thẻ cảm xúc khi VieNeu được chọn và render_mode là cream/visual: tối đa 3 thẻ/video, 1 thẻ/cảnh, chỉ [cười], [thở dài], [hắng giọng] ở đầu voice_text trước câu hoàn chỉnh. Không dùng thẻ cho stick, Edge-TTS, cảnh định nghĩa/số liệu/câu hỏi dài, hoặc chữ hiển thị/metadata.
"""
WRITE_SYS_CREAM += CONTENT_PRINCIPLES + """
- Cảnh 1 dùng figure hoặc question, có emoji/câu hỏi phù hợp tình huống.
- Đầu video: react_sad, react_worried, idea_question. Giữa: teach_explain, teach_chart, idea_bulb. Cuối: idea_thumbs, react_confident, idea_thankyou. Không lặp cùng mascot_pose quá 3 cảnh liên tiếp; với mascot khác chỉ chọn các pose có sẵn tương đương.
- Câu nhớ được dùng đúng một cảnh quote hoặc highlight.
- Chỉ dùng bignum/bars/progress cho số đã có trong brief hoặc con số gợi ý thực hành. Nếu là gợi ý, caption toàn video phải chứa nguyên cụm "gợi ý, không phải số liệu nghiên cứu"; caption cảnh bignum cũng ghi rõ cụm này. Với số liệu từ brief, chú thích "số liệu" cùng nguồn có thật, không bịa nguồn.
- Chủ đề trầm cảm, lo âu kéo dài, sức khỏe hoặc nợ nần: đúng một card gợi ý tìm người tin cậy/chuyên gia; card.footer chứa "an toàn", "chuyên gia" hoặc "người tin cậy". Không chẩn đoán.
"""
WRITE_SYS_VISUAL += CONTENT_PRINCIPLES + "\nGiữ schema visual: khoảnh khắc có emoji, câu nhớ được nằm trong lời thoại/keywords; gợi ý an toàn bằng lời nói, không thêm layout cream."
WRITE_SYS_STICK += CONTENT_PRINCIPLES + "\nGiữ schema stick: dùng face sad/surprised rồi happy; pose point để giải thích, cheer ở kết. Câu nhớ được và gợi ý an toàn nằm trong lời nói; không thêm mascot_pose/layout cream."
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
- Khoảnh khắc mở có cụ thể và dễ liên hệ không; hành trình cảm xúc có rõ không.
- Có đúng một câu nhớ được, không quá 12 từ, nằm nguyên văn trong lời thoại không.
- Kết thúc có việc cụ thể trong 24 giờ, với mốc thời gian, trước câu hỏi tương tác không.
- Số liệu có trong brief hay được ghi rõ là gợi ý, không phải số liệu nghiên cứu không; không coi danh sách facts_to_check là dữ kiện đã xác minh.
- Chủ đề nhạy cảm có đúng một card gợi ý người tin cậy/chuyên gia (cream), hoặc lời gợi ý tương đương (visual/stick) không.
ok chỉ là true khi score từ 7 trở lên và không có lỗi sự thật."""


def _write_system(s: Settings) -> str:
    mode = getattr(s, "render_mode", "visual")
    if mode == "cream":
        if s.default_mascot != "cu-thong-minh":
            from media.mascots import pose_paths
            poses = [name for name in pose_paths(s.default_mascot) if name != "base" and
                     (not name.endswith(("_open", "_blink")) or name == "talk_open")]
            return (WRITE_SYS_CREAM.split("\nmascot_pose chỉ được là một trong:")[0]
                    .replace("cu-thong-minh", s.default_mascot)
                    .replace('"file": "cu_outro.mp4", ', '')
                    + "\nmascot_pose chỉ được là một trong: " + ", ".join(poses))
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
    system = _write_system(s) + """\nNgoài các trường kịch bản trên, thêm trường publishing:
{"titles": ["3 tiêu đề khác nhau để A/B test, tối đa 100 ký tự mỗi tiêu đề"],
 "description": "mô tả dễ tìm kiếm cho TikTok/YouTube Shorts, dùng từ khóa ngành tự nhiên và lời mời tương tác",
 "hashtags": ["5 đến 10 hashtag liên quan ngành và nội dung"]}.
Không bịa số liệu, không tự nhận hashtag đang thịnh hành khi chưa có dữ liệu xác minh.
"""
    system += f"\nEngine được chọn: {s.tts_engine}; kiểu render: {s.render_mode}; tốc độ ước tính {s.words_per_sec} từ/giây; khoảng nghỉ {s.pad} giây/cảnh. Giữ thời lượng trong {s.min_sec}–{min(60,s.max_sec)} giây; ưu tiên 40–50 giây nếu cấu hình cho phép."
    if s.tts_engine != "vieneu" or s.render_mode not in ('cream','visual'):
        system += "\nCấu hình hiện tại không hỗ trợ thẻ cảm xúc: không thêm thẻ vào voice_text."
    return ask_json(system, user, s.model_write, 4000, settings=s)


def generate_publishing(cfg: dict, settings: Settings | None = None) -> dict:
    s = settings or load_settings()
    return ask_json(
        'Tạo metadata tiếng Việt cho video ngắn. Chỉ trả JSON: {"titles": ["3 tiêu đề A/B khác nhau"], '
        '"description": "mô tả SEO tự nhiên", "hashtags": ["5–10 hashtag ngành"]}. '
        'Bám sát lời thoại, không bịa dữ kiện hoặc tự nhận hashtag đang thịnh hành.',
        json.dumps({"title": cfg.get("title"), "scenes": [sc.get("voice_text") for sc in cfg.get("scenes", [])]}, ensure_ascii=False),
        s.model_write, 1200, settings=s)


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
    short_title = clean[:60]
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
