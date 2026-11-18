import json
from pathlib import Path
import shutil
import subprocess
import wave
from unittest.mock import patch

import pytest

from media import audio
from media.video_writer import write_silent_video


def wav(path, seconds=.1):
    with wave.open(str(path), 'wb') as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(22050)
        stream.writeframes(b'\0\0' * int(seconds * 22050))


@pytest.fixture(autouse=True)
def require_ffmpeg():
    if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
        pytest.skip('FFmpeg and FFprobe required')


def test_voice_concat_handles_quotes_and_spaces(tmp_path):
    work = tmp_path / "voice's folder"
    work.mkdir()
    source = work / 'source.wav'
    wav(source)
    out = work / 'voice.wav'
    audio.make_voice_track([{'_audio': str(source), 'duration': .2}] * 2, str(out), str(work))
    assert audio.probe_duration(out) == pytest.approx(.4, abs=.03)
    with wave.open(str(out)) as stream:
        assert stream.getnchannels() == 2
        assert stream.getframerate() == 44100
    assert not list(work.glob('*.partial*'))


@pytest.mark.parametrize('bgm', [False, True])
def test_final_mix_has_full_length_audio_and_video(tmp_path, bgm):
    segment = tmp_path / 'segment.mp4'
    frame = bytes([80,100,120]) * (64*96)
    write_silent_video(iter([frame] * 4), segment, .4, width=64, height=96, fps=10)
    voice = tmp_path / 'voice.wav'
    wav(voice)
    target = tmp_path / 'final.mp4'
    audio.final_mix([str(segment)], str(voice), 50, [(str(voice), 100)],
                    str(voice) if bgm else None, .2, .4, str(target), sfx_vol=.3)
    result = subprocess.run(['ffprobe','-v','error','-show_streams','-of','json',str(target)],
                            capture_output=True, check=True, timeout=10)
    streams = json.loads(result.stdout)['streams']
    assert {s['codec_type'] for s in streams} == {'audio','video'}
    assert all(float(s['duration']) == pytest.approx(.4, abs=.05) for s in streams)
    assert not list(tmp_path.glob('*.partial*'))


def test_failed_mix_keeps_previous_output(tmp_path):
    target = tmp_path / 'final.mp4'
    target.write_bytes(b'previous completed video')
    def fail(cmd):
        Path(cmd[-1]).write_bytes(b'partial data')
        raise RuntimeError('encoder failed')
    with patch.object(audio, 'run', side_effect=fail), pytest.raises(RuntimeError):
        audio.final_mix(['segment.mp4'], 'voice.wav', 0, [], None, .2, 1, target, sfx_vol=.3)
    assert target.read_bytes() == b'previous completed video'
    assert list(tmp_path.iterdir()) == [target]
