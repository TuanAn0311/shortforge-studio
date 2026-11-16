"""Run with VieNeu's own Python environment; input is a UTF-8 JSON manifest."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from media.speech_text import visible_words


def main():
    manifest = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    os.environ.setdefault("OMP_NUM_THREADS", "4")
    from vieneu import Vieneu
    tts = Vieneu(backend="onnx", precision="fp32", threads=4)
    aligner = None
    if manifest["word_timing"]:
        from faster_whisper import WhisperModel
        aligner = WhisperModel("base", device="cpu", compute_type="int8", cpu_threads=2)
    for item in manifest["items"]:
        path = Path(item["path"])
        temp = path.with_suffix(".raw.wav")
        final_temp = path.with_suffix(".pending.wav")
        try:
            audio = tts.infer(item["text"], voice=item["voice"])
            tts.save(audio, str(temp))
            subprocess.run([manifest["ffmpeg"], "-v", "error", "-y", "-i", str(temp),
                            "-af", f"atempo={manifest['speed']}", "-c:a", "pcm_s16le",
                            str(final_temp)], check=True)
            words = []
            if aligner:
                segments, _ = aligner.transcribe(str(final_temp), language="vi", word_timestamps=True)
                for segment in segments:
                    for word in segment.words or []:
                        if word.word.strip():
                            words.append({"text": word.word.strip(), "start": word.start,
                                          "dur": max(0.01, word.end-word.start)})
            os.replace(final_temp, path)
            Path(item["words_path"]).write_text(json.dumps(visible_words(words), ensure_ascii=False), encoding="utf-8")
        finally:
            temp.unlink(missing_ok=True)
            final_temp.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
