from io import BytesIO
import json
import shutil
import subprocess
from unittest.mock import Mock

import pytest

from media.video_writer import write_silent_video


@pytest.mark.parametrize("failure", ["frame", "pipe", "encoder", "mux"])
def test_failed_video_cleans_up_process_and_temporary_file(tmp_path, monkeypatch, failure):
    path = tmp_path / "intro.mp4"
    raw = tmp_path / "intro.mp4.raw.mp4"
    proc = Mock(stdin=BytesIO())
    proc.wait.return_value = 1 if failure == "encoder" else 0

    def start(*args, **kwargs):
        raw.write_bytes(b"partial video")
        return proc

    monkeypatch.setattr("media.video_writer.subprocess.Popen", start)
    mux = Mock()
    monkeypatch.setattr("media.video_writer.subprocess.run", mux)
    if failure == "pipe":
        proc.stdin = Mock(closed=False)
        proc.stdin.write.side_effect = BrokenPipeError("pipe closed")
    if failure == "mux":
        mux.side_effect = subprocess.CalledProcessError(1, "ffmpeg")

    def frames():
        yield b"frame"
        if failure == "frame":
            raise ValueError("drawing failed")

    expected = {"frame": ValueError, "pipe": BrokenPipeError,
                "encoder": RuntimeError, "mux": subprocess.CalledProcessError}
    with pytest.raises(expected[failure]):
        write_silent_video(frames(), path, 0.1, width=16, height=16, fps=30)
    assert not raw.exists()
    if failure == "mux":
        proc.kill.assert_not_called()
    else:
        proc.kill.assert_called_once()
        mux.assert_not_called()
    assert proc.wait.called
    assert proc.stdin.close.called if failure == "pipe" else proc.stdin.closed


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"),
                    reason="FFmpeg and FFprobe required")
@pytest.mark.parametrize("options", [{}, {"crf": 18, "audio_bitrate": "128k"}])
def test_video_contains_h264_and_silent_stereo_audio(tmp_path, options):
    path = tmp_path / "intro.mp4"
    write_silent_video((bytes(16 * 16 * 3) for _ in range(3)), path, 0.1,
                       width=16, height=16, fps=30, **options)
    result = subprocess.run(["ffprobe", "-v", "error", "-show_streams",
                             "-of", "json", str(path)],
                            check=True, capture_output=True, text=True)
    streams = json.loads(result.stdout)["streams"]
    video, = (s for s in streams if s["codec_type"] == "video")
    audio, = (s for s in streams if s["codec_type"] == "audio")
    assert (video["codec_name"], video["width"], video["height"]) == ("h264", 16, 16)
    assert (audio["codec_name"], audio["sample_rate"], audio["channels"]) == ("aac", "44100", 2)
    assert not path.with_name(path.name + ".raw.mp4").exists()
