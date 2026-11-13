import math
import os
import random
import struct
import wave

RATE = 44100


def _save(path, samples):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(
            struct.pack("<h", int(max(-1.0, min(1.0, x)) * 30000)) for x in samples))


def _pop():
    n = int(0.12 * RATE)
    return [math.sin(2 * math.pi * 900 * i / RATE) * math.exp(-i / RATE * 40) for i in range(n)]


def _ding():
    n = int(0.7 * RATE)
    out = []
    for i in range(n):
        t = i / RATE
        out.append((math.sin(2 * math.pi * 1320 * t) + 0.4 * math.sin(2 * math.pi * 2640 * t))
                   * math.exp(-t * 6) * 0.6)
    return out


def _whoosh():
    n = int(0.5 * RATE)
    rnd = random.Random(7)
    acc, out = 0.0, []
    for i in range(n):
        acc = 0.85 * acc + 0.15 * rnd.uniform(-1, 1)   # lọc thông thấp đơn giản
        out.append(acc * 3 * math.sin(math.pi * i / n) ** 2)
    return out


def generate(folder, overwrite=False):
    os.makedirs(folder, exist_ok=True)
    for name, fn in (("pop", _pop), ("ding", _ding), ("whoosh", _whoosh)):
        path = os.path.join(folder, f"{name}.wav")
        if overwrite or not os.path.exists(path):
            _save(path, fn())
