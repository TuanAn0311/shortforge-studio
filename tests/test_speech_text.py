from media.speech_text import visible_text, visible_words, unsupported_cues
from core.publishing import publishing_metadata
from core.checks import check_tags, validate_script


def test_remove_only_bracket_tags_from_visible_text():
    assert visible_text("Xin chào! [cười] Học tiếp. [thở dài]") == "Xin chào! Học tiếp."
    assert unsupported_cues("[cười] [thở dài] [hắng giọng]") == []
    assert unsupported_cues("[khóc]") == ["[khóc]"]


def test_split_word_boundary_tags_do_not_leak_and_keep_timing():
    words = [{"text": text, "start": i, "dur": .2} for i, text in enumerate(
        ["Xin", "[thở", "dài]", "chào", "[hắng giọng]", "bạn!"])]
    cleaned = visible_words(words)
    assert [w["text"] for w in cleaned] == ["Xin", "chào", "bạn!"]
    assert cleaned[1]["start"] == 3


def test_metadata_has_no_cues():
    meta = publishing_metadata({"caption": "Nội dung [cười]", "publishing": {
        "titles": ["Học [thở dài]"], "description": "Chào [hắng giọng]"}})
    assert all("[" not in text for text in meta["titles"] + meta["hashtags"] + [meta["description"]])


def test_edge_receives_plain_text_without_changing_script(tmp_path, monkeypatch):
    from media import audio
    from core.config import Settings
    called = []
    def tts(text, voice, rate, path):
        called.append(text)
        return [{"text": "Xin", "start": 0, "dur": .2}]
    monkeypatch.setattr(audio, "_generate_tts_with_words_file", tts)
    monkeypatch.setattr(audio, "probe_duration", lambda path: 1.0)
    scenes = [{"voice_text": "Xin [cười] chào [thở dài]"}]
    audio.synthesize(scenes, str(tmp_path), Settings(tts_engine="edge"))
    assert called == ["Xin chào"]
    assert scenes[0]["voice_text"] == "Xin [cười] chào [thở dài]"


def test_cue_placement_and_limits():
    assert check_tags([{"voice_text": "  [cười] Xin chào."}]) == []
    assert any("đầu cảnh" in error for error in check_tags([{"voice_text": "Xin [cười] chào."}]))
    assert any("tối đa 1" in error for error in check_tags([{"voice_text": "[cười] [thở dài] Xin chào."}]))
    assert any("tối đa 3" in error for error in check_tags([{"voice_text": "[cười] Xin chào."}] * 4))
    assert any("không được hỗ trợ" in error for error in check_tags([{"voice_text": "[khóc] Xin chào."}]))


def test_revised_sample_has_two_initial_cues():
    import json
    from pathlib import Path
    from media.speech_text import TAG
    path = Path(__file__).resolve().parents[1] / "examples/hoc-don-mot-dem-vieneu.json"
    script = json.loads(path.read_text(encoding="utf-8"))
    assert sum(len(TAG.findall(scene["voice_text"])) for scene in script["scenes"]) == 2
    assert validate_script(script, strict_scene_count=False, strict_duration=False) == []
