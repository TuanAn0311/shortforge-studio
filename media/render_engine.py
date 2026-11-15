"""Shared composition for Web previews and bounded, ordered multiprocessing renders."""
from __future__ import annotations

from collections import deque
from concurrent.futures import ProcessPoolExecutor
import multiprocessing
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageFilter

from media.encoding import encoder_args
from media.stickfigure import W, H, FPS

TRANSITIONS = ("none", "whip_pan", "zoom_blur", "slide_down")


def transition_image(old: Image.Image, new: Image.Image, progress: float, style: str) -> Image.Image:
    p = min(1.0, max(0.0, progress))
    if p <= 0:
        return old
    if p >= 1 or style == "none":
        return new
    q = p * p * (3 - 2 * p)
    w, h = new.size
    if style in ("whip_pan", "slide_down"):
        result = Image.new("RGB", new.size)
        if style == "whip_pan":
            offset = round(w * q)
            result.paste(old, (-offset, 0))
            result.paste(new, (w - offset, 0))
        else:
            offset = round(h * q)
            result.paste(old, (0, offset))
            result.paste(new, (0, offset - h))
        return result.filter(ImageFilter.GaussianBlur(3 * math.sin(math.pi * p)))
    if style == "zoom_blur":
        size = (round(w * (1 + 0.12 * math.sin(math.pi * p))), round(h * (1 + 0.12 * math.sin(math.pi * p))))
        layer = Image.blend(old, new, q).resize(size, Image.Resampling.BILINEAR)
        x, y = (size[0] - w) // 2, (size[1] - h) // 2
        return layer.crop((x, y, x + w, y + h)).filter(ImageFilter.GaussianBlur(5 * math.sin(math.pi * p)))
    return new


class FrameComposer:
    def __init__(self, mode, scenes, pad=0.4, work="work", transition="none", transition_duration=0.24):
        from media import cream_renderer, scene_renderer, visual_renderer, stickfigure
        self.mode = mode
        self.renderer = {"cream": cream_renderer, "stick": scene_renderer, "visual": visual_renderer}[mode]
        self.plan = self.renderer.build_plan(scenes, pad)
        self.mouth_states = None
        if mode == "cream":
            from media.lipsync import frame_states
            voice_path = Path(work) / "voice.wav"
            if voice_path.is_file():
                self.mouth_states = frame_states(voice_path, max(1, round(self.plan[-1]["end"] * FPS)))
        self.context = (visual_renderer._make_base(work) if mode == "visual" else
                        stickfigure.build_timeline(scenes) if mode == "stick" else None)
        self.styles = [sc.get("transition", transition) for sc in scenes]
        self.transition_duration = float(transition_duration)
        self.previous = None
        for item in self.plan:
            item["_shared_transitions"] = True

    def raw(self, t):
        data = (self.renderer.compose(self.plan, t, self.mouth_states) if self.mode == "cream" else
                self.renderer.compose(self.plan, self.context, t))
        return Image.frombytes("RGB", (W, H), data)

    def image(self, t):
        sc = self.renderer.scene_at(self.plan, t)
        current = self.raw(t)
        duration = min(self.transition_duration, (sc["end"] - sc["start"]) / 2)
        age = t - sc["start"]
        style = self.styles[sc["index"]]
        if sc["index"] > 0 and style != "none" and duration > 0 and age < duration:
            key = sc["index"]
            if self.previous is None or self.previous[0] != key:
                self.previous = (key, self.raw(max(0, sc["start"] - 1 / FPS)))
            current = transition_image(self.previous[1], current, age / duration, style)
        return current


_worker_composer = None


def _init_worker(options):
    global _worker_composer
    _worker_composer = FrameComposer(**options)


def _frame_chunk(bounds):
    start, end = bounds
    return [_worker_composer.image(f / FPS).tobytes() for f in range(start, end)]


def ordered_frames(options, frames, workers):
    if workers <= 1:
        composer = FrameComposer(**options)
        for f in range(frames):
            yield composer.image(f / FPS).tobytes()
        return
    # Two frames per task and at most one pending task per worker bounds RAM.
    chunks = iter((f, min(f + 2, frames)) for f in range(0, frames, 2))
    with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn"),
                             initializer=_init_worker, initargs=(options,)) as pool:
        pending = deque()
        for _ in range(workers):
            bounds = next(chunks, None)
            if bounds is not None:
                pending.append(pool.submit(_frame_chunk, bounds))
        while pending:
            for data in pending.popleft().result():
                yield data
            bounds = next(chunks, None)
            if bounds is not None:
                pending.append(pool.submit(_frame_chunk, bounds))


def render_video(mode, scenes, out_path, pad=0.4, work="work", on_progress=None,
                 encoder="libx264", workers=1, transition="none", transition_duration=0.24):
    from media import cream_renderer, scene_renderer, visual_renderer
    renderer = {"cream": cream_renderer, "stick": scene_renderer, "visual": visual_renderer}[mode]
    plan = renderer.build_plan(scenes, pad)
    frames = max(1, round(plan[-1]["end"] * FPS))
    options = dict(mode=mode, scenes=scenes, pad=pad, work=work,
                   transition=transition, transition_duration=transition_duration)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", *encoder_args(encoder), str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    source = ordered_frames(options, frames, min(4, max(1, int(workers))))
    try:
        for f, data in enumerate(source):
            proc.stdin.write(data)
            if on_progress and (f % 15 == 0 or f == frames - 1):
                on_progress(f + 1, frames)
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError(f"FFmpeg dựng hình thất bại ({encoder})")
    except BaseException:
        proc.kill()
        proc.wait()
        raise
    finally:
        source.close()
        if not proc.stdin.closed:
            try:
                proc.stdin.close()
            except OSError:
                pass
    return plan
