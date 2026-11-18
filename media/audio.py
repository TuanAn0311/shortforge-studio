from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import threading
import time

import edge_tts

from core.config import Settings, load_settings
from core.storage import temporary_output, write_json
from . import make_sfx


def run(cmd, *, timeout=1800):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg lỗi:\n" + r.stderr[-1500:])
    return r


def probe_duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=nw=1:nk=1", str(path)],
                       capture_output=True, text=True, check=True, timeout=15)
    duration = float(r.stdout.strip())
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Thời lượng âm thanh/video không hợp lệ.")
    return duration


async def _tts_with_words(text, voice, rate, mp3_path):
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words = []
    with open(mp3_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append({
                    "text": chunk["text"],
                    "start": chunk["offset"] / 1e7,
                    "dur": chunk["duration"] / 1e7,
                })
    return words


async def _tts_audio_only(text, voice, rate, mp3_path):
    """Fallback when Edge rejects word metadata but can still return audio."""
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="SentenceBoundary")
    with open(mp3_path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
    return []


def _run_async(coro):
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def _generate_tts_with_words_file(text: str, voice: str, rate: str, path: str) -> list:
    tmp = f"{path}.tmp"
    last_err: Exception | None = None
    max_attempts = 6

    for attempt in range(max_attempts):
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
            generator = _tts_with_words if attempt < 4 else _tts_audio_only
            words = _run_async(generator(text, voice, rate, tmp))
            if os.path.exists(tmp) and os.path.getsize(tmp) > 0:
                os.replace(tmp, path)
                return words
            last_err = RuntimeError("file âm thanh rỗng")
        except Exception as e:
            last_err = e
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
        if attempt < max_attempts - 1:
            time.sleep(min(2 ** attempt, 8))

    raise RuntimeError(
        f"Tạo giọng nói '{voice}' bằng Edge-TTS thất bại sau {max_attempts} lần thử: "
        f"{last_err or 'file âm thanh rỗng'}"
    ) from last_err


def _save_words(path: str, words: list) -> None:
    write_json(path, words)


def synthesize(scenes, work, settings: Settings | None = None):
    """Tạo giọng cho từng cảnh. Chỉ dùng đúng giọng đã chọn trong cài đặt."""
    cfg = settings or load_settings()
    from media.speech_text import visible_text, visible_words
    if cfg.tts_engine == "vieneu":
        from media.vieneu_audio import synthesize as synthesize_vieneu
        return synthesize_vieneu(scenes, work, cfg)
    os.makedirs(work, exist_ok=True)
    voice = (cfg.default_voice or "vi-VN-HoaiMyNeural").strip()
    rate = (cfg.default_rate or "+0%").strip()
    need_delay = False
    for s in scenes:
        text = visible_text(s["voice_text"])
        if not text:
            raise ValueError("Cảnh cần lời thoại ngoài thẻ cảm xúc.")
        key = hashlib.md5(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()[:12]
        path = os.path.join(work, f"voice_{key}.mp3")
        words_path = path.replace(".mp3", ".words.json")

        if os.path.exists(path) and os.path.getsize(path) == 0:
            os.remove(path)

        words = None
        if os.path.exists(path) and os.path.exists(words_path):
            try:
                with open(words_path, encoding="utf-8") as f:
                    cached = json.load(f)
                if isinstance(cached, list):
                    words = cached
            except (OSError, json.JSONDecodeError):
                words = None

        if words is None:
            if need_delay:
                time.sleep(0.35)
            words = _generate_tts_with_words_file(text, voice, rate, path)
            _save_words(words_path, words)
            need_delay = True

        try:
            dur = probe_duration(path)
        except (subprocess.CalledProcessError, ValueError):
            # Nếu file cache cũ bị hỏng, tạo lại một lần
            if os.path.exists(path):
                os.remove(path)
            words = _generate_tts_with_words_file(text, voice, rate, path)
            _save_words(words_path, words)
            dur = probe_duration(path)

        s["_audio"] = path
        s["_words"] = visible_words(words)
        s["duration"] = dur + cfg.pad


def make_voice_track(scenes, out_wav, work):
    segs = []
    for i, s in enumerate(scenes):
        seg = os.path.join(work, f"seg_{i:03}.wav")
        with temporary_output(seg) as temporary:
            run(["ffmpeg", "-y", "-i", s["_audio"], "-af", "apad",
                 "-t", f"{s['duration']:.3f}", "-ar", "44100", "-ac", "2", temporary])
        segs.append(seg)
    lst = os.path.join(work, "list.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for seg in segs:
            escaped = Path(seg).resolve().as_posix().replace("'", "'\\''")
            f.write(f"file '{escaped}'\n")
    with temporary_output(out_wav) as temporary:
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", temporary])


def ensure_sfx(settings: Settings | None = None, overwrite: bool = False):
    cfg = settings or load_settings()
    make_sfx.generate(str(cfg.sfx_path), overwrite=overwrite)


def final_mix(
    segments,
    voice,
    voice_offset_ms,
    sfx,
    bgm,
    bgm_vol,
    total,
    out_path,
    sfx_vol: float | None = None,
    encoder: str = "libx264",
):
    """
    Ghép hình (intro, thân, outro) trong một lần encode.
    Âm thanh gồm giọng nói, hiệu ứng (sfx là danh sách (đường dẫn, ms)),
    và nhạc nền được nén theo giọng nói (sidechain).
    """
    if sfx_vol is None:
        sfx_vol = load_settings().sfx_vol
    if not segments or not math.isfinite(total) or total <= 0:
        raise ValueError("Cần đoạn video và tổng thời lượng dương, hữu hạn.")

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    inputs, fc = [], []
    n = len(segments)
    for p in segments:
        inputs += ["-i", p]
    for i in range(n):
        fc.append(f"[{i}:v]fps=30,format=yuv420p,setsar=1[v{i}]")
    fc.append("".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vout]")

    idx = n
    inputs += ["-i", voice]
    fc.append(f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo,"
              f"adelay={voice_offset_ms}|{voice_offset_ms}[sp0]")
    labels = ["[sp0]"]
    idx += 1
    for k, (path, ms) in enumerate(sfx):
        inputs += ["-i", path]
        fc.append(f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo,"
                  f"adelay={ms}|{ms},volume={sfx_vol}[sf{k}]")
        labels.append(f"[sf{k}]")
        idx += 1

    if len(labels) == 1:
        fc.append("[sp0]acopy[speech]")
    else:
        fc.append("".join(labels) + f"amix=inputs={len(labels)}:duration=longest:normalize=0[speech]")

    if bgm:
        inputs += ["-stream_loop", "-1", "-i", bgm]
        fc.append(f"[{idx}:a]aresample=44100,aformat=channel_layouts=stereo,"
                  f"volume={bgm_vol}[bgm]")
        fc.append("[speech]asplit=2[sc][sm]")
        fc.append("[bgm][sc]sidechaincompress=threshold=0.03:ratio=6:attack=15:release=350[duck]")
        fc.append("[sm][duck]amix=inputs=2:duration=longest:normalize=0,"
                  "alimiter=limit=0.95[aout]")
    else:
        fc.append("[speech]alimiter=limit=0.95[aout]")

    fc.append(f"[aout]apad,atrim=duration={total:.3f}[audio_final]")
    from media.encoding import encoder_args
    with temporary_output(out_path) as temporary:
        run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(fc),
             "-map", "[vout]", "-map", "[audio_final]", "-t", f"{total:.3f}",
             *encoder_args(encoder), "-movflags", "+faststart",
             "-c:a", "aac", "-b:a", "192k", temporary])


_speed_locks_guard = threading.Lock()
_speed_locks: dict[str, threading.Lock] = {}


def _atempo_filter(speed: float) -> str:
    parts: list[str] = []
    rem = speed
    while rem > 2.0:
        parts.append("atempo=2.0")
        rem /= 2.0
    while rem < 0.5:
        parts.append("atempo=0.5")
        rem /= 0.5
    parts.append(f"atempo={rem:.6f}")
    return ",".join(parts)


def _has_audio_stream(path: str) -> bool:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a",
         "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return bool(r.stdout.strip())


def export_with_speed(src_path: str, out_path: str, speed: float) -> str:
    """Tạo bản sao MP4 với tốc độ phát mới (cả hình và tiếng), có cache theo mtime."""
    if abs(speed - 1.0) < 0.01:
        return str(src_path)
    if not 0.5 <= speed <= 2.5:
        raise ValueError("Tốc độ video phải nằm trong khoảng 0.5x đến 2.5x.")

    out_abs = os.path.abspath(out_path)
    with _speed_locks_guard:
        lock = _speed_locks.setdefault(out_abs, threading.Lock())

    with lock:
        src_mtime = os.path.getmtime(src_path)
        if os.path.exists(out_abs) and os.path.getsize(out_abs) > 0:
            if os.path.getmtime(out_abs) >= src_mtime:
                return out_abs

        os.makedirs(os.path.dirname(out_abs), exist_ok=True)
        tmp_path = f"{out_abs}.tmp.{threading.get_ident()}.mp4"
        try:
            cmd = [
                "ffmpeg", "-y", "-i", str(src_path),
                "-filter:v", f"setpts=PTS/{speed:.6f}",
            ]
            if _has_audio_stream(src_path):
                cmd += ["-filter:a", _atempo_filter(speed), "-c:a", "aac", "-b:a", "192k"]
            cmd += [
                "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", tmp_path,
            ]
            run(cmd)
            os.replace(tmp_path, out_abs)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
        return out_abs
