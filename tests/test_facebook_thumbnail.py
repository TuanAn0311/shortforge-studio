import pytest

from scripts import facebook_upload as fb


@pytest.mark.parametrize("mode", ["draft", "publish", "schedule"])
def test_video_upload_includes_intro_thumbnail(tmp_path, monkeypatch, mode):
    video, cover = tmp_path / "sample.mp4", tmp_path / "intro.jpg"
    video.write_bytes(b"video-data")
    cover.write_bytes(b"intro-frame")
    monkeypatch.setattr(fb, "upload_thumbnail", lambda path: cover)
    class Accepted:
        ok = True
        status_code = 200
        def json(self): return {"id": "42"}
    def post(url, **kwargs):
        assert kwargs["files"]["source"][1].read() == b"video-data"
        assert kwargs["files"]["thumb"][1].read() == b"intro-frame"
        assert kwargs["files"]["thumb"][2] == "image/jpeg"
        assert kwargs["data"]["published"] == ("true" if mode == "publish" else "false")
        if mode == "schedule":
            assert "scheduled_publish_time" in kwargs["data"]
        return Accepted()
    monkeypatch.setattr(fb.requests, "post", post)
    result = fb.upload_video(video, "Caption", page_id="123", token="test-token", publish=mode=="publish",
                             publish_at=int(fb.time.time()+3600) if mode=="schedule" else None)
    assert result["id"] == "42"


def test_missing_thumbnail_stops_before_network(tmp_path, monkeypatch):
    video = tmp_path / "sample.mp4"
    video.write_bytes(b"video")
    monkeypatch.setattr(fb.requests, "post", lambda *a, **k: pytest.fail("Network must not be called"))
    with pytest.raises(ValueError, match="thumbnail"):
        fb.upload_video(video, "Caption", page_id="123", token="test-token", thumbnail_path=tmp_path/"missing.jpg")
