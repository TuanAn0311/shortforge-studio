from __future__ import annotations

from typing import Any

from core.config import Settings, load_settings
from media.cream_layouts_ext import NEW_REQUIRED

POSES = {"stand", "wave", "point", "cheer", "walk"}
FACES = {"happy", "surprised", "sad"}
ZOOMS = {"in", "out"}
ICONS = {"question", "check", "warning"}
RENDER_MODES = {"visual", "stick", "cream"}
MAX_KEYWORD_WORDS = 3
MAX_KEYWORDS = 4
MAX_TITLE_CHARS = 60


def _mode(cfg: dict[str, Any], s: Settings) -> str:
    mode = cfg.get("render_mode") or getattr(s, "render_mode", "visual")
    return mode if mode in RENDER_MODES else "visual"


def estimate_seconds(cfg: dict[str, Any], settings: Settings | None = None) -> float:
    """Ước tính tổng thời lượng từ số từ, dùng trước khi tạo giọng nói."""
    s = settings or load_settings()
    scenes = cfg.get("scenes") or []
    words = sum(len(str(sc.get("voice_text", "")).split()) for sc in scenes)
    body = words / max(s.words_per_sec, 0.5) + s.pad * len(scenes)

    title = cfg.get("title") or {}
    raw_intro_d = float(title.get("duration") if title.get("duration") is not None else 3.0)
    intro_d = raw_intro_d if (str(title.get("text", "")).strip() and raw_intro_d > 0) else 0.0

    outro = cfg.get("outro") or {}
    raw_outro_d = float(outro.get("duration") if outro.get("duration") is not None else 2.5)
    outro_d = raw_outro_d if raw_outro_d > 0 and (outro.get("text") or outro.get("duration")) else 0.0

    return body + intro_d + outro_d


def _clean_keywords(sc: dict[str, Any]) -> list[str]:
    """Chuẩn hóa keywords: bỏ rỗng, giới hạn số từ mỗi cụm."""
    raw = sc.get("keywords") or []
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    for k in raw:
        text = " ".join(str(k).split())
        if not text:
            continue
        words = text.split()
        out.append(" ".join(words[:MAX_KEYWORD_WORDS]))
        if len(out) >= MAX_KEYWORDS:
            break
    return out


def _valid_prop(p: Any) -> bool:
    if not isinstance(p, dict):
        return False
    if p.get("kind") == "number":
        return 1 <= len(str(p.get("text", ""))) <= 4
    if p.get("kind") == "icon":
        return p.get("name") in ICONS
    return False


def validate_script(
    cfg: dict[str, Any],
    settings: Settings | None = None,
    *,
    strict_scene_count: bool = True,
    strict_duration: bool = True,
) -> list[str]:
    """Trả về danh sách lỗi. Đồng thời chuẩn hóa các trường bị thiếu hoặc sai nhỏ."""
    s = settings or load_settings()
    mode = _mode(cfg, s)
    cfg["render_mode"] = mode
    errs: list[str] = []

    title = cfg.get("title") or {}
    if len(str(title.get("text", ""))) > MAX_TITLE_CHARS:
        errs.append(f"tiêu đề dài quá {MAX_TITLE_CHARS} ký tự")

    scenes = cfg.get("scenes") or []
    if not scenes:
        errs.append("kịch bản cần ít nhất 1 cảnh")
    elif strict_scene_count and not 4 <= len(scenes) <= 10:
        errs.append(f"số cảnh là {len(scenes)}, cần từ 4 đến 10")

    shakes = 0
    for i, sc in enumerate(scenes, 1):
        if not str(sc.get("voice_text", "")).strip():
            errs.append(f"cảnh {i}: thiếu lời thoại")

        if mode == "stick":
            if sc.get("pose") not in POSES:
                errs.append(f"cảnh {i}: pose '{sc.get('pose')}' không hợp lệ")
            sc["move_x"] = float(sc.get("move_x") or 0) if sc.get("pose") == "walk" else 0.0
        elif mode == "visual":
            emoji = str((sc.get("visual") or {}).get("emoji", "")).strip()
            if not emoji:
                errs.append(f"cảnh {i}: thiếu visual.emoji")
            kws = _clean_keywords(sc)
            sc["keywords"] = kws
            if not kws:
                errs.append(f"cảnh {i}: cần ít nhất 1 keyword")
        elif mode == "cream":
            sc["mascot"] = sc.get("mascot") or "cu-thong-minh"
            sc["mascot_pose"] = sc.get("mascot_pose") or "talk_normal"

        sc["face"] = sc.get("face") if sc.get("face") in FACES else "happy"
        sc["zoom"] = sc.get("zoom") if sc.get("zoom") in ZOOMS else "in"
        sc["shake"] = bool(sc.get("shake", False))
        shakes += int(sc["shake"])
        sc["sfx"] = bool(sc.get("sfx", True))

        if sc.get("prop") and not _valid_prop(sc["prop"]):
            sc["prop"] = None
        sc.pop("duration", None)

    if strict_scene_count and shakes > 2:
        errs.append("có quá 2 cảnh rung")

    if strict_scene_count and mode == "cream" and scenes:
        errs.extend(layout_problems(scenes))

    if scenes and strict_duration:
        total = estimate_seconds(cfg, s)
        if not s.min_sec <= total <= s.max_sec:
            errs.append(f"độ dài ước tính {total:.0f} giây, cần từ {s.min_sec} đến {s.max_sec}")

    return errs


REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "bignum": ("big",),
    "bars": ("bars",),
    "steps": ("steps",),
    "compare": ("left", "right"),
    "checklist": ("checks",),
    "quote": ("quote",),
    "card": ("card",),
    "pills": ("pills",),
    **{k: tuple(v) for k, v in NEW_REQUIRED.items()},
}
ICONIC = {"figure", "icons"}


def layout_problems(scenes: list[dict[str, Any]]) -> list[str]:
    """Kiểm tra trường bắt buộc và độ đa dạng của layout trong kịch bản cream."""
    probs: list[str] = []
    layouts: list[str] = []
    for i, sc in enumerate(scenes, 1):
        lay = str(sc.get("layout") or "figure").strip()
        layouts.append(lay)
        for field in REQUIRED_FIELDS.get(lay, ()):
            val = sc.get(field)
            if val is None or val == "" or val == [] or val == {}:
                probs.append(f"cảnh {i} (layout={lay}) thiếu trường '{field}'")
    if len(scenes) >= 4:
        iconic_cnt = sum(1 for lay in layouts if lay in ICONIC)
        if iconic_cnt > len(scenes) * 0.45:
            probs.append(
                f"quá nhiều cảnh chỉ dùng icon/figure ({iconic_cnt}/{len(scenes)}); "
                "nên dùng bignum, bars, steps, compare, checklist hoặc quote"
            )
        if len(set(layouts)) < 3:
            probs.append("nên dùng ít nhất 3 loại layout khác nhau trong video")
    return probs


def script_warnings(cfg: dict[str, Any], settings: Settings | None = None) -> list[str]:
    """Cảnh báo nhẹ khi chỉnh sửa thủ công (không chặn render)."""
    s = settings or load_settings()
    mode = _mode(cfg, s)
    warns: list[str] = []
    scenes = cfg.get("scenes") or []

    if scenes and not 4 <= len(scenes) <= 10:
        warns.append(f"Số cảnh hiện tại là {len(scenes)} (khuyến nghị 4–10 cảnh).")

    shakes = sum(1 for sc in scenes if sc.get("shake"))
    if mode == "stick" and shakes > 2:
        warns.append(f"Có {shakes} cảnh rung (khuyến nghị tối đa 2).")

    if mode == "cream" and scenes:
        warns.extend(layout_problems(scenes))

    if mode == "visual":
        for i, sc in enumerate(scenes, 1):
            kws = sc.get("keywords") or []
            if len(kws) > MAX_KEYWORDS:
                warns.append(f"Cảnh {i} có {len(kws)} keyword (khuyến nghị tối đa {MAX_KEYWORDS}).")
            for k in kws:
                if len(str(k).split()) > MAX_KEYWORD_WORDS:
                    warns.append(f"Cảnh {i}: keyword '{k}' dài hơn {MAX_KEYWORD_WORDS} từ.")
                    break
            if not (sc.get("visual") or {}).get("emoji"):
                warns.append(f"Cảnh {i} chưa có emoji.")

    if scenes:
        total = estimate_seconds(cfg, s)
        if not s.min_sec <= total <= s.max_sec:
            warns.append(f"Thời lượng ước tính {total:.1f}s (mục tiêu {s.min_sec}–{s.max_sec}s).")
    return warns