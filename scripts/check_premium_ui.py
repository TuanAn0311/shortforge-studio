"""Isolated browser acceptance for all six workspaces; no external service calls."""
import json
from pathlib import Path
import socket
import sys
import threading
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from playwright.sync_api import sync_playwright
from PIL import Image
import uvicorn
from core.config import Settings
from core.pipeline import create_manual_job
import web.server as server_module
import core.recovery


def main():
    sys.stdout.reconfigure(encoding='utf-8',errors='replace')
    artifacts = ROOT / '.test-artifacts/premium'
    artifacts.mkdir(parents=True,exist_ok=True)
    settings = Settings(jobs_dir=str(artifacts/'jobs'),output_dir=str(artifacts/'output'),
                        sfx_dir=str(artifacts/'sfx'),music_dir=str(artifacts/'music'),
                        openai_api_key='preview-not-a-real-key',anthropic_api_key='preview-not-a-real-key')
    cfg={'render_mode':'cream','title':{'text':'Một ý tưởng nhỏ','duration':0},'caption':'Bắt đầu từ một thay đổi nhỏ mỗi ngày.',
         'scenes':[{'layout':'typewriter','text':'Bắt đầu từ hôm nay','voice_text':'Mỗi ngày, dành một chút thời gian cho điều bạn muốn làm.','mascot':'none'}]}
    job=create_manual_job('Một ý tưởng nhỏ mỗi ngày',cfg,settings)
    poster=artifacts/'poster.png';Image.new('RGB',(180,320),'#f4e8d2').save(poster)
    with socket.socket() as listener:
        listener.bind(('127.0.0.1',0));port=listener.getsockname()[1]
    app_server=uvicorn.Server(uvicorn.Config(server_module.app,host='127.0.0.1',port=port,log_level='error'))
    thread=threading.Thread(target=app_server.run,daemon=True)
    errors=[];checks=[]
    with patch.object(server_module,'load_settings',return_value=settings),patch.object(core.recovery,'recover_interrupted',return_value={}),patch('web.asyncio_compat.BASE_DIR',artifacts):
        thread.start()
        try:
            deadline=time.monotonic()+20
            while not app_server.started:
                if time.monotonic()>deadline:raise RuntimeError('Server startup timeout')
                time.sleep(.05)
            with sync_playwright() as playwright:
                browser=playwright.chromium.launch()
                page=browser.new_page(viewport={'width':1440,'height':1000},reduced_motion='reduce')
                page.on('pageerror',lambda error:errors.append(str(error)))
                # Browser fixtures supply lists without reading or changing the user's queue.
                page.route('**/api/posts/status',lambda route:route.fulfill(json={'configured':False}))
                page.route('**/api/posts/sources',lambda route:route.fulfill(json={'sources':[]}))
                page.route('**/api/posts',lambda route:route.fulfill(json={'posts':[]}))
                page.route('**/api/auto/status',lambda route:route.fulfill(json={'auto_publish_enabled':False,'max_posts_per_day':3,'min_gap_hours':2,'facebook_configured':False,'today_scheduled':0,'next_publish_at':None}))
                page.route('**/api/auto/jobs',lambda route:route.fulfill(json={'jobs':[]}))
                page.route('**/api/outputs',lambda route:route.fulfill(json={'outputs':[{'filename':'mot-thay-doi-nho.mp4','size':123456,'caption':cfg['caption']}]}))
                page.route('**/api/outputs/*/thumbnail',lambda route:route.fulfill(path=str(poster),content_type='image/png'))
                page.goto(f'http://127.0.0.1:{port}',wait_until='networkidle')
                for width in (1440,1280,1024,768,390):
                    page.set_viewport_size({'width':width,'height':1000 if width>900 else 844})
                    for tab in ('studio','outputs','posting','automatic','audio','settings'):
                        page.locator(f'.nav-btn[data-tab="{tab}"]').click()
                        page.wait_for_timeout(200)
                        page.evaluate('window.scrollTo(0,0)')
                        assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),(width,tab,'overflow')
                        assert page.locator('.tab-panel.active').get_attribute('id')=='tab-'+tab
                        if width>900:
                            nav=page.locator('.nav-tabs').bounding_box();health=page.locator('.health-bar').bounding_box()
                            assert nav['y']+nav['height']<=health['y'],(width,tab,'sidebar order')
                        checks.append(f'{width}:{tab}')
                        if width in (1440,390):
                            page.screenshot(path=str(artifacts/f'{tab}-{width}.png'))
                page.evaluate("void studioConfirm('Xóa video','Video sẽ bị xóa khỏi thư viện.','Xóa video')")
                assert page.locator('dialog[open]').count()==1
                page.keyboard.press('Escape')
                assert page.locator('dialog[open]').count()==0
                # Default action navigates to the existing creation form; no creation request is sent.
                page.locator('[data-new-video]').click()
                assert page.locator('#ideaInput').evaluate('(el)=>el===document.activeElement')
                page.route('**/api/music',lambda route:route.fulfill(status=503,json={'error':'Lỗi thư viện thử nghiệm.'}))
                page.locator('.nav-btn[data-tab=audio]').click()
                page.locator('#musicList-error').wait_for(state='visible')
                assert page.locator('#musicList-error button').inner_text()=='Thử lại'
                page.unroute('**/api/music')
                page.locator('#musicList-error button').click()
                page.locator('#musicList-error').wait_for(state='hidden')
                browser.close()
            assert not errors,errors
            print(json.dumps({'result':'passed','workspace_checks':len(checks),'browser_errors':errors,'screenshots':str(artifacts.relative_to(ROOT))},ensure_ascii=False))
        finally:
            app_server.should_exit=True;thread.join(timeout=20)


if __name__=='__main__':main()
