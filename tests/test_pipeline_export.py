from dataclasses import replace
import json
import subprocess
import wave
from unittest.mock import patch

from core import pipeline
from core.config import Settings


def test_local_pipeline_exports_real_video_without_external_services(tmp_path, monkeypatch):
    settings = replace(Settings(), jobs_dir=str(tmp_path / 'jobs'), output_dir=str(tmp_path / 'output'),
                       sfx_dir=str(tmp_path / 'sfx'), music_dir=str(tmp_path / 'music'),
                       render_mode='cream', default_mascot='none', pad=0, scene_transition='none')
    cfg = {'render_mode':'cream', 'mascot':'none', 'title':{'text':'Test','duration':0},
           'outro':{'duration':0}, 'caption':'Local export', 'hashtags':['#test'],
           'scenes':[{'layout':'typewriter','text':'Test','voice_text':'Test','mascot':'none','sfx':False}]}
    job = pipeline.create_manual_job('acceptance', cfg, settings)
    def synthesize(scenes, work, settings):
        from pathlib import Path
        path = Path(work) / 'test.wav'
        with wave.open(str(path),'wb') as stream:
            stream.setnchannels(1); stream.setsampwidth(2); stream.setframerate(22050)
            stream.writeframes(b'\0\0' * 6615)
        for scene in scenes:
            scene.update(_audio=str(path), _words=[{'text':'Test','start':0,'dur':.3}], duration=.3)
    monkeypatch.setattr(pipeline.audio, 'synthesize', synthesize)
    with patch('core.publishing.urlopen') as webhook:
        final, duration = pipeline.step_render_video(cfg, job, settings)
        webhook.assert_not_called()
    output = settings.output_path / (job.name + '.mp4')
    assert output.read_bytes() == final.read_bytes()
    assert output.with_suffix('.txt').is_file()
    assert output.with_suffix('.metadata.json').is_file()
    assert json.loads((job / 'work/render_signature.json').read_text())
    result = subprocess.run(['ffprobe','-v','error','-show_streams','-of','json',str(output)],
                            capture_output=True,check=True,timeout=10)
    streams = json.loads(result.stdout)['streams']
    assert {s['codec_type'] for s in streams} == {'video','audio'}
    assert .2 < duration < .5
