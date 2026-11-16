from scripts import facebook_upload as fb


def test_env_changes_are_read_without_restart(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    monkeypatch.setattr(fb, "CREDENTIALS_FILE", path)
    monkeypatch.setenv("FB_PAGE_TOKEN", "cached-old-token")
    path.write_text("FB_PAGE_ID=123\nFB_PAGE_TOKEN=first\n", encoding="utf-8")
    assert fb.facebook_credentials() == ("123", "first")
    path.write_text("FB_PAGE_ID=123\nFB_PAGE_TOKEN=replacement\n", encoding="utf-8")
    assert fb.facebook_credentials() == ("123", "replacement")


def test_blank_saved_token_does_not_reuse_expired_env(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    monkeypatch.setattr(fb, "CREDENTIALS_FILE", path)
    monkeypatch.setenv("FB_PAGE_TOKEN", "expired")
    path.write_text("FB_PAGE_ID=123\nFB_PAGE_TOKEN=\n", encoding="utf-8")
    assert fb.facebook_credentials() == ("123", "")
