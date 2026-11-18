from __future__ import annotations

import copy
import hashlib
import json
import os
import tempfile
import random
import shutil
import time
import threading
import sys
import unicodedata
from pathlib import Path
from typing import Any, Callable

from ai.brain import analyze_idea, default_manual_script, review_script, write_script
from ai.client import FatalAIError
from core.checks import estimate_seconds, script_warnings, validate_script, quality_problems
from core.config import Settings, load_settings
from media import audio, cream_renderer, hook_intro, intro, intro_stick, outro, scene_renderer, visual_renderer

LogCallback = Callable[[str], None]
ProgressCallback = Callable[[str, int], None]

RENDER_MODES = ("visual", "stick", "cream")
RENDERERS = {"visual": visual_renderer, "stick": scene_renderer, "cream": cream_renderer}
_render_slot = threading.BoundedSemaphore(1)


def resolve_render_mode(cfg: dict[str, Any], s: Settings) -> str:
    mode = cfg.get("render_mode") or getattr(s, "render_mode", "visual")
    return mode if mode in RENDER_MODES else "visual"


def _renderer(mode: str):
    return RENDERERS[mode]


def log(job: str | Path, msg: str, on_log: LogCallback | None = None) -> str:
    line = f"{time.strftime('%H:%M:%S')} {msg}"
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        encoding = getattr(sys.stdout, 'encoding', None) or 'utf-8'
        print(line.encode(encoding, errors='replace').decode(encoding), flush=True)
    log_path = Path(job) / "log.txt"
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    if on_log:
        on_log(line)
    return line


def slugify(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = "".join(c if c.isalnum() else "-" for c in s.lower())
    return "-".join(p for p in s.split("-") if p)[:50] or "video"


def safe_child(root: Path, name: str) -> Path:
    if not name or "/" in name or "\\" in name or ".." in name:
        raise ValueError(f"Tên không hợp lệ: {name}")
    target = (root / name).resolve()
    root_resolved = root.resolve()
    if target.parent != root_resolved:
        raise ValueError("Đường dẫn không hợp lệ")
    return target


def load_json(path: str | Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str | Path, obj: Any) -> None:
    from core.storage import write_json
    write_json(path, obj)


def export_file(source: Path, target: Path) -> None:
    """Expose an output only after its complete contents have been copied."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=target.stem + "-", suffix=".partial", dir=target.parent)
    os.close(fd)
    try:
        shutil.copyfile(source, temporary)
        os.replace(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)


def new_job(idea: str, settings: Settings | None = None) -> Path:
    s = settings or load_settings()
    jobs_root = s.jobs_path
    jobs_root.mkdir(parents=True, exist_ok=True)
    stem = f"{time.strftime('%Y%m%d-%H%M%S')}-{slugify(idea)}"
    idx = 0
    while True:
        job = jobs_root / (stem if idx == 0 else f"{stem}-{idx}")
        try:
            job.mkdir()
            break
        except FileExistsError:
            idx += 1
    (job / "idea.txt").write_text(idea.strip(), encoding="utf-8")
    return job


def create_manual_job(
    idea: str,
    script_cfg: dict[str, Any] | None = None,
    settings: Settings | None = None,
) -> Path:
    s = settings or load_settings()
    job = new_job(idea, s)
    cfg = copy.deepcopy(script_cfg) if script_cfg else default_manual_script(idea)
    cfg["render_mode"] = resolve_render_mode(cfg, s)
    errs = validate_script(cfg, s, strict_scene_count=False, strict_duration=False)
    if errs:
        raise ValueError("; ".join(errs))
    save_json(job / "script.json", cfg)
    write_caption(job, cfg, {})
    return job


def step_analyze(
    idea: str,
    job: str | Path,
    settings: Settings | None = None,
    on_log: LogCallback | None = None,
    on_progress: ProgressCallback | None = None,
    force: bool = False,
) -> dict[str, Any]:
    s = settings or load_settings()
    job_path = Path(job)
    path = job_path / "brief.json"
    if path.exists() and not force:
        return load_json(path)
    if on_progress:
        on_progress("Phân tích ý tưởng", 10)
    log(job_path, "phân tích ý tưởng", on_log)
    brief = analyze_idea(idea, settings=s)
    save_json(path, brief)
    if on_progress:
        on_progress("Đã tạo brief", 25)
    return brief


def step_write_script(
    brief: dict[str, Any],
    job: str | Path,
    settings: Settings | None = None,
    on_log: LogCallback | None = None,
    on_progress: ProgressCallback | None = None,
    force: bool = False,
) -> dict[str, Any]:
    s = settings or load_settings()
    job_path = Path(job)
    path = job_path / "script.json"
    if path.exists() and not force:
        return load_json(path)

    feedback: str | None = None
    best: dict[str, Any] | None = None

    for attempt in range(1, s.max_attempts + 1):
        if on_progress:
            on_progress(f"Viết kịch bản (lần {attempt}/{s.max_attempts})", 25 + attempt * 8)
        log(job_path, f"viết kịch bản, lần {attempt}", on_log)
        try:
            cfg = write_script(brief, feedback, settings=s)
        except FatalAIError:
            raise
        except (ValueError, RuntimeError) as e:
            feedback = f"JSON không hợp lệ: {e}"
            log(job_path, feedback, on_log)
            continue

        cfg["render_mode"] = resolve_render_mode(cfg, s)
        errs = validate_script(cfg, s)
        if errs:
            feedback = "Lỗi kỹ thuật: " + "; ".join(errs)
            log(job_path, feedback, on_log)
            continue

        best = cfg
        warnings = quality_problems(cfg, s)
        if warnings:
            cfg['quality_warnings'] = warnings
        else:
            cfg.pop('quality_warnings', None)
        state_path = job_path / 'state.json'
        if state_path.exists():
            state = load_json(state_path)
            if isinstance(state, dict):
                state['quality_warnings'] = warnings
                save_json(state_path, state)
        with (job_path / 'log.jsonl').open('a', encoding='utf-8') as events:
            events.write(json.dumps({'time': time.strftime('%Y-%m-%dT%H:%M:%S'),
                                     'stage': 'quality', 'level': 'warning' if warnings else 'info',
                                     'attempt': attempt, 'quality_warnings': warnings}, ensure_ascii=False) + '\n')
        if warnings and attempt < s.max_attempts:
            feedback = 'Cảnh báo chất lượng cần sửa: ' + '; '.join(warnings)
            log(job_path, feedback, on_log)
            continue
        rv = review_script(cfg, brief, settings=s)
        log(job_path, f"đánh giá: điểm {rv.get('score')}, {'đạt' if rv.get('ok') else 'chưa đạt'}", on_log)
        if rv.get("ok"):
            save_json(path, cfg)
            return cfg
        feedback = "Nhận xét chất lượng: " + "; ".join(rv.get("issues", []) + warnings)

    if best is None:
        raise RuntimeError("không tạo được kịch bản hợp lệ")
    log(job_path, "cảnh báo: kịch bản chưa đạt đánh giá, nên xem lại trước khi đăng", on_log)
    best["needs_review"] = True
    save_json(path, best)
    return best


def pick_music(cfg: dict[str, Any], settings: Settings | None = None) -> str | None:
    s = settings or load_settings()
    file = (cfg.get("music") or {}).get("file")
    if file and os.path.exists(file):
        return file
    music_dir = s.music_path
    if music_dir.is_dir():
        files = [
            f.name for f in music_dir.iterdir()
            if f.is_file() and f.suffix.lower() in (".mp3", ".wav", ".m4a")
        ]
        if files:
            return str(music_dir / random.choice(files))
    return None


def _clear_render_artifacts(work: Path, final_path: Path) -> None:
    for name in ("voice.wav", "intro.mp4", "outro.mp4", "list.txt"):
        p = work / name
        if p.exists():
            p.unlink()
    for pattern in ("body_*.mp4", "seg_*.wav", "final_speed_*.mp4"):
        for p in work.glob(pattern):
            p.unlink()
    if final_path.exists():
        final_path.unlink()


def step_render_video(
    cfg: dict[str, Any],
    job: str | Path,
    settings: Settings | None = None,
    on_log: LogCallback | None = None,
    on_progress: ProgressCallback | None = None,
    force: bool = False,
) -> tuple[Path, float]:
    if not _render_slot.acquire(blocking=False):
        if on_progress:
            on_progress("Đang chờ lượt render", 50)
        _render_slot.acquire()
    try:
        return _step_render_video(cfg, job, settings, on_log, on_progress, force)
    finally:
        _render_slot.release()


def _step_render_video(cfg, job, settings=None, on_log=None, on_progress=None, force=False):
    s = settings or load_settings()
    job_path = Path(job)
    work = job_path / "work"
    work.mkdir(parents=True, exist_ok=True)
    final = job_path / "final.mp4"

    if force:
        _clear_render_artifacts(work, final)

    cfg_copy = copy.deepcopy(cfg)
    cfg_copy["render_mode"] = resolve_render_mode(cfg_copy, s)
    if s.tts_engine != 'vieneu' or cfg_copy['render_mode'] not in ('cream','visual'):
        from media.speech_text import TAG, visible_text
        for scene in cfg_copy.get('scenes', []):
            if isinstance(scene, dict) and TAG.search(str(scene.get('voice_text',''))):
                scene['voice_text'] = visible_text(scene['voice_text'])
                log(job_path, 'Đã gỡ thẻ cảm xúc do engine/kiểu render không hỗ trợ.', on_log)
    errs = validate_script(cfg_copy, s, strict_scene_count=False, strict_duration=False)
    if errs:
        raise ValueError("Kịch bản không hợp lệ: " + "; ".join(errs))

    from media.mascots import ROOT as mascots_root
    asset_version = max((p.stat().st_mtime_ns for p in mascots_root.rglob("*") if p.is_file()), default=0)
    outro_cfg = cfg_copy.get("outro") or {}
    default_outro = "cu_outro.mp4" if cfg_copy["render_mode"] == "cream" and (cfg_copy.get("mascot") or s.default_mascot) == "cu-thong-minh" else None
    outro_path = s.resolve(outro_cfg.get("file") or default_outro) if (outro_cfg.get("file") or default_outro) else None
    outro_version = outro_path.stat().st_mtime_ns if outro_path and outro_path.is_file() else 0
    signature = hashlib.sha256(json.dumps(["cream-lipsync-v1", "outro-asset-v2", outro_version,
        cfg_copy, s.default_voice, s.default_rate, s.pad, s.tts_engine, s.vieneu_voice, s.vieneu_word_timing,
        s.video_encoder, s.scene_transition, s.transition_duration, asset_version], sort_keys=True,
        ensure_ascii=False).encode()).hexdigest()
    signature_file = work / "render_signature.json"
    try:
        previous_signature = load_json(signature_file)
    except (OSError, ValueError):
        previous_signature = None
    if previous_signature != signature:
        _clear_render_artifacts(work, final)

    mode = cfg_copy["render_mode"]
    renderer = _renderer(mode)
    scenes = cfg_copy["scenes"]
    audio.ensure_sfx(s)

    if on_progress:
        on_progress("Tạo giọng nói (TTS)", 55)
    log(job_path, "tạo giọng nói", on_log)
    audio.synthesize(scenes, str(work), settings=s)
    from media.preview import timing_key
    save_json(work / "timings.json", {"key": timing_key(scenes, s), "scenes": [
        {"duration": sc["duration"], "_words": sc.get("_words", [])} for sc in scenes]})

    from media.encoding import select_encoder
    encoder = select_encoder(s.video_encoder)
    log(job_path, f"encoder: {encoder}; tiến trình vẽ: {s.render_workers}", on_log)

    voice = work / "voice.wav"
    if not voice.exists():
        audio.make_voice_track(scenes, str(voice), str(work))

    body = work / f"body_{mode}.mp4"
    if not body.exists():
        log(job_path, f"dựng hình (kiểu {mode})", on_log)

        def _frame_cb(cur: int, total_frames: int) -> None:
            if on_progress and total_frames > 0:
                pct = 60 + int(25 * cur / total_frames)
                on_progress(f"Dựng hình ({cur}/{total_frames} khung)", pct)

        from media.render_engine import render_video
        render_video(mode, scenes, str(body), pad=s.pad, on_progress=_frame_cb, work=str(work),
                     encoder=encoder, workers=s.render_workers,
                     transition=cfg_copy.get("transition", s.scene_transition),
                     transition_duration=s.transition_duration)

    plan = renderer.build_plan(scenes, s.pad)
    body_d = plan[-1]["end"]

    segments: list[str] = []
    intro_d = 0.0
    intro_sfx: list[tuple[str, int]] = []
    title = cfg_copy.get("title") or {}
    raw_intro_d = float(title.get("duration") if title.get("duration") is not None else 2.5)
    if title.get("text") and raw_intro_d > 0:
        intro_d = raw_intro_d
        style = title.get("style", "simple")
        p = work / "intro.mp4"
        if not p.exists():
            if on_progress:
                on_progress("Tạo đoạn mở đầu (Intro)", 86)
            if style == "hook":
                hook_intro.render(title["text"], str(p), intro_d,
                                  emojis=title.get("emojis"),
                                  pose=title.get("mascot_pose", "react_surprised"),
                                  mascot=title.get("mascot") or cfg_copy.get("mascot") or s.default_mascot)
            elif style == "stick":
                intro_stick.make_intro_stick(title["text"], str(p), intro_d)
            else:
                intro.make_intro(title["text"], str(p), intro_d)
        if style == "hook":
            intro_sfx = [(sp, int(st * 1000)) for sp, st in hook_intro.sfx_events(s)]
        segments.append(str(p))
    segments.append(str(body))

    outro_d = 0.0
    oc = cfg_copy.get("outro")
    if oc:
        mascot = cfg_copy.get("mascot") or s.default_mascot
        outro_file = oc.get("file") or ("cu_outro.mp4" if mode == "cream" and mascot == "cu-thong-minh" else None)
        resolved_outro = s.resolve(outro_file) if outro_file else None
        raw_outro_d = float(oc.get("duration") if oc.get("duration") is not None else 2.5)
        if resolved_outro and resolved_outro.exists() and (oc.get("file") or raw_outro_d > 0):
            p_str = str(resolved_outro)
            outro_d = audio.probe_duration(p_str)
            segments.append(p_str)
        elif raw_outro_d > 0:
            outro_d = raw_outro_d
            p = work / "outro.mp4"
            if not p.exists():
                if on_progress:
                    on_progress("Tạo đoạn kết (Outro)", 89)
                outro.make_outro(oc.get("text", ""), str(p), outro_d)
            segments.append(str(p))

    sfx = intro_sfx + [
        (p, int(t * 1000))
        for p, t in renderer.sfx_events(plan, intro_d, settings=s)
        if os.path.exists(p)
    ]
    total = intro_d + body_d + outro_d

    if on_progress:
        on_progress("Ghép âm thanh & xuất video", 92)
    log(job_path, "ghép âm thanh và xuất video", on_log)
    audio.final_mix(
        segments,
        str(voice),
        int(intro_d * 1000),
        sfx,
        pick_music(cfg_copy, s),
        s.bgm_vol,
        total,
        str(final),
        sfx_vol=s.sfx_vol,
        encoder=encoder,
    )

    s.output_path.mkdir(parents=True, exist_ok=True)
    slug = job_path.name
    caption_file = job_path / "caption.txt"
    if caption_file.exists():
        export_file(caption_file, s.output_path / f"{slug}.txt")
    from core.publishing import write_metadata, deliver_export
    metadata = write_metadata(job_path, cfg_copy)
    export_file(job_path / "metadata.json", s.output_path / f"{slug}.metadata.json")
    export_file(final, s.output_path / f"{slug}.mp4")
    report = deliver_export(job_path, s, metadata)
    for warning in report["errors"]:
        log(job_path, f"cảnh báo xuất bản: {warning}", on_log)
    save_json(signature_file, signature)

    if on_progress:
        on_progress("Hoàn tất", 100)
    log(job_path, f"xong: {total:.1f}s, {final}", on_log)
    return final, total


def write_caption(job: str | Path, cfg: dict[str, Any], brief: dict[str, Any]) -> None:
    from media.speech_text import visible_text
    from core.publishing import write_metadata
    write_metadata(Path(job), cfg, brief)
    caption = cfg.get("caption") or brief.get("caption", "")
    tags = " ".join(cfg.get("hashtags") or brief.get("hashtags", []))
    (Path(job) / "caption.txt").write_text(f"{visible_text(caption)}\n\n{visible_text(tags)}\n", encoding="utf-8")


def run_idea(
    idea: str,
    job: str | Path,
    settings: Settings | None = None,
    on_log: LogCallback | None = None,
    on_progress: ProgressCallback | None = None,
    force: bool = False,
) -> Path:
    s = settings or load_settings()
    job_path = Path(job)
    final = job_path / "final.mp4"
    if final.exists() and not force:
        log(job_path, "đã có video, bỏ qua", on_log)
        if on_progress:
            on_progress("Hoàn tất", 100)
        return final

    script_path = job_path / "script.json"
    brief_path = job_path / "brief.json"

    if script_path.exists() and not force:
        cfg = load_json(script_path)
        brief = load_json(brief_path) if brief_path.exists() else {}
    else:
        brief = step_analyze(idea, job_path, s, on_log, on_progress, force=force)
        cfg = step_write_script(brief, job_path, s, on_log, on_progress, force=force)
        write_caption(job_path, cfg, brief)

    final, total = step_render_video(cfg, job_path, s, on_log, on_progress, force=force)
    if not s.min_sec <= total <= s.max_sec + 5:
        log(job_path, f"cảnh báo: video dài {total:.1f}s, ngoài khoảng mục tiêu", on_log)
    return final


def list_jobs(settings: Settings | None = None) -> list[dict[str, Any]]:
    s = settings or load_settings()
    root = s.jobs_path
    if not root.is_dir():
        return []

    items: list[dict[str, Any]] = []
    for d in sorted(root.iterdir(), key=lambda p: p.name, reverse=True):
        if not d.is_dir():
            continue
        idea_file = d / "idea.txt"
        brief_file = d / "brief.json"
        script_file = d / "script.json"
        final_file = d / "final.mp4"
        log_file = d / "log.txt"

        idea = idea_file.read_text(encoding="utf-8").strip() if idea_file.exists() else d.name
        est_dur = None
        scene_count = 0
        title_text = ""
        render_mode = ""
        if script_file.exists():
            try:
                sc_data = load_json(script_file)
                scene_count = len(sc_data.get("scenes") or [])
                est_dur = round(estimate_seconds(sc_data, s), 1)
                title_text = (sc_data.get("title") or {}).get("text", "")
                render_mode = resolve_render_mode(sc_data, s)
            except (OSError, json.JSONDecodeError, KeyError, ValueError):
                pass

        last_log = ""
        has_error = False
        if log_file.exists():
            lines = [ln.strip() for ln in log_file.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
            if lines:
                last_log = lines[-1]
                has_error = any("lỗi" in ln.lower() or "error" in ln.lower() for ln in lines[-5:])

        if final_file.exists():
            status = "done"
        elif has_error:
            status = "error"
        elif script_file.exists():
            status = "script_ready"
        elif brief_file.exists():
            status = "brief_ready"
        else:
            status = "draft"

        items.append({
            "slug": d.name,
            "idea": idea,
            "title": title_text,
            "render_mode": render_mode,
            "has_brief": brief_file.exists(),
            "has_script": script_file.exists(),
            "has_video": final_file.exists(),
            "scene_count": scene_count,
            "est_duration": est_dur,
            "last_log": last_log,
            "status": status,
        })
    return items


def get_job_detail(slug: str, settings: Settings | None = None) -> dict[str, Any]:
    s = settings or load_settings()
    d = safe_child(s.jobs_path, slug)
    if not d.is_dir():
        raise FileNotFoundError(f"Không tìm thấy job: {slug}")

    idea = (d / "idea.txt").read_text(encoding="utf-8").strip() if (d / "idea.txt").exists() else ""
    brief = load_json(d / "brief.json") if (d / "brief.json").exists() else None
    script = load_json(d / "script.json") if (d / "script.json").exists() else None
    caption = (d / "caption.txt").read_text(encoding="utf-8") if (d / "caption.txt").exists() else ""
    log_text = (d / "log.txt").read_text(encoding="utf-8", errors="replace") if (d / "log.txt").exists() else ""
    final_file = d / "final.mp4"

    warnings: list[str] = []
    est_duration = None
    render_mode = ""
    if script:
        warnings = script_warnings(script, s)
        est_duration = round(estimate_seconds(script, s), 1)
        render_mode = resolve_render_mode(script, s)

    return {
        "slug": d.name,
        "idea": idea,
        "brief": brief,
        "script": script,
        "caption": caption,
        "metadata": load_json(d / "metadata.json") if (d / "metadata.json").exists() else None,
        "export_status": load_json(d / "export_status.json") if (d / "export_status.json").exists() else None,
        "log": log_text,
        "render_mode": render_mode,
        "has_video": final_file.exists(),
        "video_size": final_file.stat().st_size if final_file.exists() else 0,
        "est_duration": est_duration,
        "warnings": warnings,
    }


def delete_job(slug: str, settings: Settings | None = None) -> None:
    s = settings or load_settings()
    d = safe_child(s.jobs_path, slug)
    if not d.is_dir():
        raise FileNotFoundError(f"Không tìm thấy job: {slug}")
    shutil.rmtree(d)


def list_outputs(settings: Settings | None = None) -> list[dict[str, Any]]:
    s = settings or load_settings()
    root = s.output_path
    if not root.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for p in sorted(root.glob("*.mp4"), key=lambda x: x.stat().st_mtime, reverse=True):
        txt = p.with_suffix(".txt")
        items.append({
            "filename": p.name,
            "size": p.stat().st_size,
            "mtime": int(p.stat().st_mtime),
            "caption": txt.read_text(encoding="utf-8") if txt.exists() else "",
        })
    return items


def list_music(settings: Settings | None = None) -> list[dict[str, Any]]:
    s = settings or load_settings()
    root = s.music_path
    if not root.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for p in sorted(root.iterdir(), key=lambda x: x.name.lower()):
        if p.is_file() and p.suffix.lower() in (".mp3", ".wav", ".m4a"):
            items.append({"filename": p.name, "size": p.stat().st_size})
    return items
