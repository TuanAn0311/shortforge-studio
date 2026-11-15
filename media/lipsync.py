"""Frame-aligned mouth states derived from the rendered voice WAV."""
from __future__ import annotations

import array
import math
import wave
from pathlib import Path

from media.stickfigure import FPS

CLOSED, OPEN = 0, 1
THRESHOLD = 0.32
MIN_HOLD = 2


def frame_states(wav_path: str | Path, frames: int) -> list[tuple[int, float]]:
    path = Path(wav_path)
    if not path.is_file():
        return [(CLOSED, 0.0)] * frames
    with wave.open(str(path), "rb") as wav:
        channels, width, rate = wav.getnchannels(), wav.getsampwidth(), wav.getframerate()
        if width != 2 or channels not in (1, 2):
            raise ValueError("Lip sync requires mono/stereo 16-bit PCM WAV")
        samples = array.array("h")
        samples.frombytes(wav.readframes(wav.getnframes()))
    if channels == 2:
        samples = array.array("h", ((samples[i] + samples[i + 1]) // 2
                                      for i in range(0, len(samples) - 1, 2)))
    hop = rate / FPS
    raw = []
    for frame in range(frames):
        start, end = int(frame * hop), min(len(samples), int((frame + 1) * hop))
        raw.append(math.sqrt(sum(value * value for value in samples[start:end]) / (end - start)) / 32768
                   if end > start else 0.0)
    peak = max(raw, default=0.0)
    levels, envelope = [], 0.0
    for value in raw:
        value = min(1.0, value / (peak * 0.7)) if peak else 0.0
        envelope = value if value > envelope else envelope * 0.8
        levels.append(envelope)
    states, current, held = [], CLOSED, MIN_HOLD
    for level in levels:
        wanted = OPEN if level > THRESHOLD else CLOSED
        if wanted != current and held >= MIN_HOLD:
            current, held = wanted, 0
        held += 1
        states.append((current, level))
    return states
