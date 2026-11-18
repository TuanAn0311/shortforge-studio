"""Optional browser smoke check: python scripts/check_studio_ui.py (requires Playwright/Chromium)."""
from __future__ import annotations

import json
from pathlib import Path
import socket
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright
import uvicorn

from core.config import Settings
from core.pipeline import create_manual_job
import web.server as web_server


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    import core.recovery
    # This standalone smoke check must never reconcile the user's real queue.
    core.recovery.recover_interrupted = lambda: {}
    artifacts = ROOT / ".test-artifacts"
    artifacts.mkdir(exist_ok=True)
    import web.asyncio_compat
    web.asyncio_compat.BASE_DIR = artifacts
    settings = Settings(jobs_dir=str(artifacts / "jobs"), output_dir=str(artifacts / "output"),
                        music_dir=str(artifacts / "music"), sfx_dir=str(artifacts / "sfx"))
    cfg = {"render_mode": "cream", "title": {"text": "Studio Preview", "duration": 0},
           "scenes": [{"layout": "bignum", "big": 3, "unit": "bước", "caption": "Kiểm tra studio",
                       "mascot": "cu-thong-minh", "voice_text": "Ba bước đơn giản giúp bạn tạo video ngắn."},
                      {"layout": "question", "question": "Bạn đã sẵn sàng?", "answer": "Bắt đầu nhé!",
                       "mascot": "none", "voice_text": "Chọn một cảnh và xem trước ngay trên trình duyệt."}]}
    job = create_manual_job("Browser smoke", cfg, settings)
    web_server.load_settings = lambda: settings
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(web_server.app, host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not server.started:
        if time.monotonic() > deadline:
            raise RuntimeError("Test server did not start")
        time.sleep(0.05)
    errors, preview_times = [], []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 1100})
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("response", lambda response: preview_times.append(response.headers.get("server-timing")) if response.url.endswith("/preview") else None)
            page.goto(f"http://127.0.0.1:{port}")
            page.locator('.subtab[data-subtab="script"]').click()
            page.locator("#scenePreviewImage").wait_for(state="visible")
            page.wait_for_function("document.getElementById('scenePreviewImage').naturalWidth === 360")
            page.locator("#scenePreviewAuto").uncheck()
            assert page.locator(".timeline-block").count() == 2
            assert page.locator('[data-studio-field="layout"]').first.input_value() == "bignum"
            page.locator('[data-studio-field="layout"]').first.select_option("quote")
            page.locator('[data-studio-field="quote"]').fill("Một thay đổi nhỏ mỗi ngày.")
            page.locator('[data-studio-field="who"]').fill("ShortForge")
            page.locator('[data-field="voice_text"]').first.fill("Lời thoại chỉnh sửa trực tiếp trên Web.")
            with page.expect_response(lambda response: response.url.endswith("/preview")) as preview:
                page.locator("#btnScenePreview").click()
            assert preview.value.status == 200
            page.locator('[data-timeline-scene="0"]').drag_to(page.locator('[data-timeline-scene="1"]'))
            assert page.locator('[data-studio-field="layout"]').first.input_value() == "question"
            page.locator("#scTransition").select_option("whip_pan")
            page.locator("#scPublishTitles").fill("Tiêu đề A\nTiêu đề B\nTiêu đề C")
            page.locator("#scPublishDescription").fill("Mô tả SEO cho video kiểm tra.")
            page.locator("#scPublishTags").fill("#shorts #robot")
            with page.expect_response(lambda response: response.request.method == "PUT" and response.url.endswith("/script")) as saved:
                page.locator("#btnSaveScript").click()
            assert saved.value.status == 200
            data = saved.value.json()["script"]
            assert data["publishing"]["titles"] == ["Tiêu đề A", "Tiêu đề B", "Tiêu đề C"]
            assert data["scenes"][1]["voice_text"] == "Lời thoại chỉnh sửa trực tiếp trên Web."
            assert data["transition"] == "whip_pan"
            page.locator("#scRenderMode").select_option("visual")
            assert page.locator('[data-studio-field="keywords"]').count() == 2
            page.locator("#scRenderMode").select_option("stick")
            assert page.locator('.scene-card:visible [data-field="pose"]').first.is_visible()
            page.locator("#scRenderMode").select_option("cream")
            page.locator("#scenePreviewAuto").check()
            page.locator('[data-timeline-scene="1"]').click()
            page.wait_for_function("document.getElementById('scenePreviewStatus').textContent.includes('ms')")
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(path=str(artifacts / "studio-editor.png"), full_page=True)
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.locator("#scenePreviewImage").is_visible()
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(path=str(artifacts / "studio-mobile.png"), full_page=True)
            # Pagination keeps the entire draft while only the current page is visible.
            page.locator('#scenePreviewAuto').uncheck()
            page.evaluate("""() => {
              while(state.scriptDraft.scenes.length<7)state.scriptDraft.scenes.push(structuredClone(state.scriptDraft.scenes[0]));
              studio.selected=0;renderScriptEditor();
            }""")
            assert page.locator('.scene-card:visible').count()==1
            voice=page.locator('.scene-card:visible [data-field="voice_text"]')
            voice.fill('Nội dung được giữ khi chuyển trang.')
            page.locator('[data-scene-page=next]').first.click()
            assert page.locator('.scene-card:visible').get_attribute('data-idx')=='1'
            page.locator('[data-scene-page=prev]').first.click()
            assert page.locator('.scene-card:visible [data-field="voice_text"]').input_value()=='Nội dung được giữ khi chuyển trang.'
            page.locator('[data-timeline-scene="6"]').click()
            assert page.locator('.scene-card:visible').get_attribute('data-idx')=='6'
            page.locator('#scenePageSize').select_option('3')
            assert page.locator('.scene-card:visible').count()==1
            page.locator('.scene-card:visible [data-act=up]').click()
            assert page.locator('.scene-card.scene-selected').get_attribute('data-idx')=='5'
            assert page.locator('.scene-card.scene-selected').is_visible()
            page.locator('.scene-card.scene-selected [data-act=down]').click()
            assert page.locator('.scene-card:visible').get_attribute('data-idx')=='6'
            page.locator('.scene-card:visible [data-act=del]').click()
            assert page.locator('.scene-card:visible').count()==3
            page.locator('#btnAddScene').click()
            assert page.locator('.scene-card:visible').get_attribute('data-idx')=='6'
            page.locator('#scenePageSize').select_option('0')
            assert page.locator('.scene-card:visible').count()==7
            assert page.locator('[data-scene-page=next]').first.is_disabled()
            assert not page.evaluate('document.documentElement.scrollWidth>innerWidth')
            browser.close()
        assert not errors, errors
        print(json.dumps({"result": "passed", "browser_errors": errors, "preview_server_timings": preview_times,
                          "screenshots": [".test-artifacts/studio-editor.png", ".test-artifacts/studio-mobile.png"]}, indent=2))
    finally:
        server.should_exit = True
        thread.join(timeout=10)


if __name__ == "__main__":
    main()
