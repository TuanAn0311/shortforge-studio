from __future__ import annotations

from typing import Any
import math
import re

from core.config import Settings, load_settings
from media.speech_text import visible_text, unsupported_cues, TAG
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
    if not isinstance(cfg, dict):
        return 0.0
    scenes = cfg.get("scenes") or []
    words = sum(len(visible_text(sc.get("voice_text", "")).split()) for sc in scenes)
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


def check_tags(scenes) -> list[str]:
    errors, total = [], 0
    for i, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            continue
        text = str(scene.get("voice_text", ""))
        tags = list(TAG.finditer(text))
        total += len(tags)
        if len(tags) > 1:
            errors.append(f"cảnh {i}: có {len(tags)} thẻ cảm xúc, tối đa 1")
        for tag in unsupported_cues(text):
            errors.append(f"cảnh {i}: thẻ {tag} không được hỗ trợ")
        if tags and text[:tags[0].start()].strip():
            errors.append(f"cảnh {i}: thẻ cảm xúc phải đặt ở đầu cảnh")
    if total > 3:
        errors.append(f"video có {total} thẻ cảm xúc, tối đa 3")
    return errors


def quality_problems(cfg: dict[str, Any], settings: Settings | None = None) -> list[str]:
    """Deterministic editorial warnings; never mutates a draft or verifies factual claims."""
    s = settings or Settings()
    if not isinstance(cfg, dict) or not isinstance(cfg.get('scenes'), list):
        return []
    scenes = [scene for scene in cfg['scenes'] if isinstance(scene, dict)]
    if not scenes:
        return []
    warnings = []
    layouts = [scene.get('layout') for scene in scenes]
    mode = cfg.get('render_mode') or ('cream' if any(layouts) else s.render_mode)
    if layouts[0] in ('bignum', 'bars'):
        warnings.append('Cảnh 1 mở bằng số liệu; nên dùng tình huống cụ thể hoặc câu hỏi.')
    if mode == 'cream':
        memorable = [scene for scene in scenes if scene.get('layout') in ('quote','highlight')]
        if len(memorable) != 1:
            warnings.append('Cần đúng một cảnh quote hoặc highlight làm câu nhớ được.')
        for scene in memorable:
            line = str(scene.get('quote' if scene.get('layout') == 'quote' else 'text') or '').strip()
            if not line or len(line.split()) > 12:
                warnings.append('Câu nhớ được cần ngắn gọn, không quá 12 từ.')
            if line and line not in visible_text(scene.get('voice_text', '')):
                warnings.append('Câu nhớ được phải nằm nguyên văn trong voice_text của cảnh đó.')
    last = visible_text(scenes[-1].get('voice_text', '')).casefold()
    cues = ('tối nay','sáng mai','hôm nay','trước khi ngủ','trong 24 giờ','thử','ghi','chọn')
    if not any(re.search(r'(?<!\w)' + re.escape(cue) + r'(?!\w)', last) for cue in cues):
        warnings.append('Cảnh cuối cần việc làm cụ thể hoặc mốc thời gian trong 24 giờ.')
    previous, streak = None, 0
    for scene in scenes:
        pose = scene.get('mascot_pose')
        streak = streak + 1 if pose and pose == previous else 1
        previous = pose
        if pose and streak == 4:
            warnings.append('Có hơn 3 cảnh liên tiếp dùng cùng mascot_pose; nên đổi nhịp cảm xúc.')
    tagged = any(TAG.search(str(scene.get('voice_text',''))) for scene in scenes)
    if tagged and (s.tts_engine != 'vieneu' or mode not in ('cream','visual')):
        warnings.append('Thẻ cảm xúc chỉ hỗ trợ VieNeu ở cream/visual; sẽ gỡ thẻ khi tạo giọng.')
    for index, scene in enumerate(scenes, 1):
        if scene.get('layout') in ('bignum','bars','progress'):
            caption = (str(cfg.get('caption','')) + ' ' + str(scene.get('caption',''))).casefold()
            if not any(word in caption for word in ('số liệu','gợi ý')):
                warnings.append(f'Cảnh {index}: số liệu cần chú thích nguồn hoặc nêu rõ là gợi ý.')
    spoken = ' '.join(visible_text(scene.get('voice_text','')) for scene in scenes)
    # Include all script fields so a sensitive claim on a card is not overlooked.
    import json
    whole = json.dumps({key: value for key, value in cfg.items()
                       if key not in ('quality_warnings','needs_review')}, ensure_ascii=False).casefold()
    sensitive = ('trầm cảm','lo âu kéo dài','nợ','vay','đầu tư','thuốc','liều')
    if any(re.search(r'(?<!\w)' + re.escape(word) + r'(?!\w)', whole) for word in sensitive):
        safe_card = any(scene.get('layout') == 'card' and isinstance(scene.get('card'),dict)
                        and any(term in str(scene['card'].get('footer','')).casefold()
                                for term in ('an toàn','chuyên gia','người tin cậy')) for scene in scenes)
        if mode == 'cream' and not safe_card:
            warnings.append('Chủ đề nhạy cảm cần card có footer gợi ý an toàn, chuyên gia hoặc người tin cậy.')
        elif mode != 'cream' and not any(term in spoken.casefold() for term in ('chuyên gia','người tin cậy')):
            warnings.append('Chủ đề nhạy cảm cần lời gợi ý tìm chuyên gia hoặc người tin cậy.')
    try:
        duration = estimate_seconds(cfg, s)
        if duration > 60:
            warnings.append(f'Thời lượng ước tính {duration:.1f}s vượt 60 giây.')
        elif duration < 30:
            warnings.append(f'Thời lượng ước tính {duration:.1f}s dưới 30 giây.')
    except (TypeError,ValueError,AttributeError):
        pass  # Technical validation owns malformed fields.
    return list(dict.fromkeys(warnings))


def validate_script(
    cfg: dict[str, Any],
    settings: Settings | None = None,
    *,
    strict_scene_count: bool = True,
    strict_duration: bool = True,
) -> list[str]:
    """Trả về danh sách lỗi. Đồng thời chuẩn hóa các trường bị thiếu hoặc sai nhỏ."""
    s = settings or load_settings()
    if not isinstance(cfg, dict):
        return ["kịch bản phải là JSON object"]
    if "render_mode" in cfg and not isinstance(cfg["render_mode"], str):
        return ["render_mode phải là chuỗi"]
    mode = _mode(cfg, s)
    cfg["render_mode"] = mode
    errs: list[str] = []
    if not isinstance(cfg.get("publishing", {}), dict):
        errs.append("publishing phải là object")

    from media.mascots import pose_paths, safe_name
    from media.render_engine import TRANSITIONS
    if cfg.get("transition", s.scene_transition) not in TRANSITIONS:
        errs.append("chuyển cảnh không hợp lệ")

    title = cfg.get("title") or {}
    if not isinstance(title, dict) or not isinstance(cfg.get("outro") or {}, dict):
        return ["title và outro phải là object"]
    for label, section in (("title", title), ("outro", cfg.get("outro") or {})):
        try:
            value = float(section.get("duration", 0))
            if not math.isfinite(value) or value < 0:
                raise ValueError()
        except (TypeError, ValueError):
            errs.append(f"{label}: thời lượng không hợp lệ")
    if len(str(title.get("text", ""))) > MAX_TITLE_CHARS:
        errs.append(f"tiêu đề dài quá {MAX_TITLE_CHARS} ký tự")

    scenes = cfg.get("scenes") or []
    if not isinstance(scenes, list):
        return errs + ["scenes phải là danh sách"]
    if not scenes:
        errs.append("kịch bản cần ít nhất 1 cảnh")
    elif strict_scene_count and not 4 <= len(scenes) <= 10:
        errs.append(f"số cảnh là {len(scenes)}, cần từ 4 đến 10")

    if s.tts_engine == 'vieneu' and mode in ('cream','visual'):
        errs.extend(check_tags(scenes))
    shakes = 0
    for i, sc in enumerate(scenes, 1):
        if not isinstance(sc, dict):
            errs.append(f"cảnh {i}: phải là object")
            continue
        invalid_fields = [key for key in ("layout", "pose", "face", "zoom", "mascot", "mascot_pose")
                          if key in sc and not isinstance(sc[key], str)]
        if invalid_fields:
            errs.append(f"cảnh {i}: {', '.join(invalid_fields)} phải là chuỗi")
            continue
        if not isinstance(sc.get("visual") or {}, dict):
            errs.append(f"cảnh {i}: visual phải là object")
            continue
        if sc.get("transition", "none") not in TRANSITIONS:
            errs.append(f"cảnh {i}: chuyển cảnh không hợp lệ")
        if not isinstance(sc.get("voice_text"), str) or not sc.get("voice_text", "").strip():
            errs.append(f"cảnh {i}: thiếu lời thoại")
        elif not visible_text(sc["voice_text"]):
            errs.append(f"cảnh {i}: cần lời thoại ngoài thẻ cảm xúc")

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
            from media.cream_renderer import ALL_LAYOUTS, _layout
            layout = sc.get("layout") or _layout(sc)
            sc["layout"] = layout
            if layout not in ALL_LAYOUTS:
                errs.append(f"cảnh {i}: layout không hợp lệ")
                continue
            list_rule = {"cycle": ("nodes", 2, 4), "stack": ("tiers", 2, 4), "calendar": ("days", 1, 7)}.get(layout)
            if list_rule:
                field, minimum, maximum = list_rule
                values = sc.get(field, ["T2", "T3", "T4", "T5", "T6", "T7", "CN"] if field == "days" else None)
                if not isinstance(values, list) or not minimum <= len(values) <= maximum or any(not isinstance(x, str) or not x.strip() for x in values):
                    errs.append(f"cảnh {i}: {field} cần {minimum}–{maximum} chuỗi không rỗng")
            if layout == "calendar":
                marked = sc.get("marked")
                days = sc.get("days", ["T2", "T3", "T4", "T5", "T6", "T7", "CN"])
                if not isinstance(marked, list) or any(type(x) is not int or not 0 <= x < (len(days) if isinstance(days, list) else 0) for x in marked):
                    errs.append(f"cảnh {i}: marked cần các chỉ số ngày hợp lệ, bắt đầu từ 0")
            if layout in ("typewriter", "chapter"):
                field, limit = ("text", 80) if layout == "typewriter" else ("title", 40)
                if not isinstance(sc.get(field), str) or not sc[field].strip() or len(sc[field]) > limit:
                    errs.append(f"cảnh {i}: {field} cần chuỗi không rỗng, tối đa {limit} ký tự")
            for key in ("pills", "bars", "steps", "checks", "items", "cells", "rows", "emphasis", "brands"):
                if key in sc and not isinstance(sc[key], list):
                    errs.append(f"cảnh {i}: {key} phải là danh sách")
            for key in ({"compare": ("left", "right"), "card": ("card",)}.get(layout, ())):
                if key in sc and not isinstance(sc[key], dict):
                    errs.append(f"cảnh {i}: {key} phải là object")
            item_key = {"timeline": "items", "grid": "cells", "myth": "rows"}.get(layout)
            if item_key and isinstance(sc.get(item_key), list) and any(not isinstance(item, dict) for item in sc[item_key]):
                errs.append(f"cảnh {i}: từng phần tử trong {item_key} phải là object")
            if layout == "bars" and isinstance(sc.get("bars"), list):
                try:
                    if any(not isinstance(row, list) or len(row) != 2 or not math.isfinite(float(row[1])) for row in sc["bars"]):
                        raise ValueError()
                except (ValueError, TypeError):
                    errs.append(f"cảnh {i}: bars cần các cặp [nhãn, số]")
            if layout == "icons" and sc.get("left") and not isinstance(sc["left"], str):
                errs.append(f"cảnh {i}: left của icons phải là emoji dạng chuỗi")
            sc["mascot"] = sc.get("mascot") or cfg.get("mascot") or s.default_mascot
            sc["mascot_pose"] = sc.get("mascot_pose") or "talk_normal"
            try:
                safe_name(sc["mascot_pose"])
                if sc["mascot"] not in ("none", "off"):
                    safe_name(sc["mascot"])
                    if not pose_paths(sc["mascot"]):
                        errs.append(f"cảnh {i}: không tìm thấy mascot '{sc['mascot']}'")
            except ValueError as exc:
                errs.append(f"cảnh {i}: {exc}")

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

    if errs:
        return errs
    if strict_scene_count and mode == "cream" and scenes:
        errs.extend(layout_problems(scenes))

    if scenes and strict_duration:
        total = estimate_seconds(cfg, s)
        if not s.min_sec <= total <= s.max_sec:
            errs.append(f"độ dài ước tính {total:.0f} giây, cần từ {s.min_sec} đến {s.max_sec}")

    quality_problems(cfg, s)  # Editorial warnings never become validation errors.
    return errs


REQUIRED_FIELDS: dict[str, tuple[str, ...]] = {
    "cycle": ("nodes",), "stack": ("tiers",), "calendar": ("marked",),
    "typewriter": ("text",), "chapter": ("title",),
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
            if lay == "calendar" and field == "marked" and isinstance(val, list):
                continue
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
    warns.extend(quality_problems(cfg, s))
    return list(dict.fromkeys(warns))
