"""A frame preview never invokes TTS or FFmpeg."""
from __future__ import annotations

from collections import OrderedDict
import copy
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import threading

from PIL import Image

from core.checks import validate_script
from media.render_engine import FrameComposer

_lock = threading.Lock()
_composers: OrderedDict = OrderedDict()


def timing_key(scenes, settings):
    text = json.dumps([settings.default_voice, settings.default_rate, settings.pad,
                       settings.tts_engine, settings.vieneu_voice, settings.vieneu_word_timing,
                       [s.get("voice_text", "") for s in scenes]], ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def preview_frame(cfg, settings, job: Path, scene_index=0, seconds=0.8):
    if not isinstance(cfg, dict):
        raise ValueError("Script phải là JSON object")
    cfg = copy.deepcopy(cfg)
    errors = validate_script(cfg, settings, strict_scene_count=False, strict_duration=False)
    if errors:
        raise ValueError("; ".join(errors))
    scenes = cfg["scenes"]
    if not 0 <= scene_index < len(scenes) or not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Cảnh/thời điểm xem trước không hợp lệ")
    # Ignore injected private timings in JSON; use actual timings only when narration and voice match.
    for sc in scenes:
        sc.pop("_words", None)
    source = "estimated"
    timing_path = job / "work" / "timings.json"
    try:
        timings = json.loads(timing_path.read_text(encoding="utf-8"))
        if timings["key"] == timing_key(scenes, settings) and len(timings["scenes"]) == len(scenes):
            for scene, timing in zip(scenes, timings["scenes"]):
                scene.update(duration=timing["duration"], _words=timing["_words"])
            source = "tts"
    except (OSError, ValueError, KeyError, TypeError):
        pass
    for sc in scenes:
        sc.setdefault("duration", len(sc["voice_text"].split()) / max(0.5, settings.words_per_sec) + settings.pad)
    from media.mascots import list_mascots
    # Asset mtimes invalidate preview cache after a pack is updated.
    from media.mascots import ROOT
    stamp = max((p.stat().st_mtime_ns for p in ROOT.rglob("*") if p.is_file()), default=0)
    options = dict(mode=cfg["render_mode"], scenes=scenes, pad=settings.pad,
                   work=str(job / "work"), transition=cfg.get("transition", settings.scene_transition),
                   transition_duration=settings.transition_duration)
    key = hashlib.sha256(json.dumps([options, stamp], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    with _lock:
        composer = _composers.get(key)
        if composer is None:
            list_mascots()
            composer = FrameComposer(**options)
            _composers[key] = composer
        _composers.move_to_end(key)
        while len(_composers) > 6:
            _composers.popitem(last=False)
        sc = composer.plan[scene_index]
        t = min(sc["end"] - 0.001, sc["start"] + seconds)
        frame = composer.image(t)
        frame.thumbnail((360, 640), Image.Resampling.BILINEAR)
        output = BytesIO()
        frame.save(output, format="PNG", compress_level=1)
    return output.getvalue(), source, sc["end"] - sc["start"]
