# ShortForge Studio (Automation Video AI Draw)

**Vận hành ổn định trên máy cục bộ:** `python run_ui.py --production`. Chế độ này tắt reload, giới hạn host loopback và ngăn hai Studio cùng xử lý một bộ job. Xem [hướng dẫn cài đặt, sao lưu và nghiệm thu](docs/11-van-hanh.md). Dùng `python scripts/check_environment.py` để kiểm tra cài đặt offline mà không in thông tin đăng nhập.

Chạy `python run_ui.py` để bật tự nạp lại: sửa Python trong `core/`, `media/`, `ai/`, `web/` sẽ khởi động lại server; sửa HTML/CSS/JS sẽ cập nhật trang và giữ tab đang mở. Khi đang nhập nội dung, trang hiện nút tải bản mới để tránh mất dữ liệu. Dùng `python run_ui.py --no-reload` khi chạy render/upload dài, vì khởi động lại server có thể ngắt tác vụ đang chạy. Sau khi bật tính năng này lần đầu, cần chạy lại Studio một lần.

Studio hỗ trợ **preview cảnh, timeline kéo thả, nhiều mascot, chuyển cảnh, phụ đề nảy theo từ, metadata A/B, đồng bộ thư mục/webhook, GPU encoding và vẽ frame nhiều tiến trình**. Xem [hướng dẫn các tính năng Studio](docs/04-nang-cap-studio.md) để sử dụng và cấu hình.

Hệ thống tự động tạo video ngắn dọc **9:16 (`1080x1920`, `30 fps`)** với đồ họa Pillow, ghép âm thanh/hiệu ứng bằng FFmpeg, tạo giọng đọc tiếng Việt bằng Edge-TTS, hỗ trợ biên kịch bằng AI (**Anthropic** hoặc **OpenAI-compatible**) hoặc soạn kịch bản thủ công trực tiếp trên Web Studio.

---

## 1. Cấu trúc thư mục (`project/`)

```text
project/
├── pipeline.py                 # Entry point CLI (chạy 1 ý tưởng, batch --file, hoặc --ui)
├── run_ui.py                   # Entry point khởi chạy Web Studio (Starlette + Uvicorn)
├── .env.example                # Mẫu biến môi trường cho API key
├── topics.txt                  # Danh sách ý tưởng mẫu (hỗ trợ nạp batch)
├── settings.json               # Cấu hình lưu từ Web UI (tự tạo khi lưu cài đặt)
│
├── core/
│   ├── config.py               # Settings dataclass, BASE_DIR, load/save settings.json & .env
│   ├── checks.py               # validate_script, estimate_seconds, script_warnings
│   └── pipeline.py             # Điều phối từng bước + quản lý jobs/outputs/music
│
├── ai/
│   ├── client.py               # Unified AIClient (Anthropic / OpenAI-compatible), parse_json, FatalAIError
│   └── brain.py                # analyze_idea, write_script, review_script, default_manual_script
│
├── media/
│   ├── stickfigure.py          # Vẽ nhân vật người que (supersampling 2x), pose blending, timeline
│   ├── intro.py                # Intro chữ tối giản + load_font
│   ├── intro_stick.py          # Intro hoạt cảnh người que đi vào -> nhảy -> vẫy tay
│   ├── outro.py                # Outro người que vẫy tay + dòng chữ kết
│   ├── scene_renderer.py       # Dựng thân video: camera zoom/shake, đạo cụ (prop), phụ đề pop, progress bar
│   ├── make_sfx.py             # Tự tổng hợp hiệu ứng âm thanh (pop.wav, ding.wav, whoosh.wav)
│   └── audio.py                # Tạo giọng Edge-TTS/VieNeu đã chọn và final_mix FFmpeg
│
├── web/
│   ├── server.py               # Starlette REST API, JobRunner nền, SSE live logs (/api/jobs/{slug}/events)
│   └── static/
│       ├── index.html          # 6 tab: Studio, Output, Đăng bài, Tự động, Âm thanh, Cài đặt
│       ├── styles.css          # Dark-mode responsive UI
│       └── app.js              # Logic frontend: trình soạn thảo từng cảnh trực quan, JSON thô, preview video
│
├── tests/
│   └── test_*.py               # Kiểm thử API, lưu trữ, render/audio, khôi phục và vận hành
│
├── music/                      # Nhạc nền (.mp3, .wav, .m4a)
├── sfx/                        # Tự sinh file SFX mặc định (pop.wav, ding.wav, whoosh.wav)
├── jobs/                       # Mỗi job nằm ở jobs/<YYYYMMDD-HHMMSS>-<slug>/
└── output/                     # Video thành phẩm (<slug>.mp4) và caption (<slug>.txt)
```

---

## 2. Luồng xử lý (Pipeline Flow)

Mỗi video tương ứng với một thư mục trong `jobs/<timestamp>-<slug>/`:

1. **Ý tưởng (`idea.txt`)**: Tạo qua CLI hoặc Web UI (`new_job` / `create_manual_job`).
2. **Phân tích Brief (`brief.json`)** — `core.pipeline.step_analyze`:
   - Gọi `ai.brain.analyze_idea` với prompt `ANALYZE_SYS` (có tùy chọn `web_search_20250305` nếu bật `use_web_search` và dùng Anthropic).
3. **Viết & Kiểm duyệt Kịch bản (`script.json`, `caption.txt`)** — `core.pipeline.step_write_script`:
   - Vòng lặp tối đa `max_attempts` lần:
     1. `ai.brain.write_script` sinh JSON kịch bản từ `brief.json` (+ `feedback` nếu lần trước chưa đạt).
     2. `core.checks.validate_script` kiểm tra kỹ thuật (`4–10` cảnh, tiêu đề `<= 60` ký tự, pose hợp lệ, tối đa `2` cảnh `shake`, ước tính thời lượng trong `min_sec..max_sec`) và chuẩn hóa giá trị mặc định.
     3. `ai.brain.review_script` chấm điểm (`1–10`); đạt khi `ok == true`. Nếu hết số lần thử mà có bản hợp lệ kỹ thuật thì gắn `"needs_review": true`.
   - Có thể bỏ qua bước 2 & 3 bằng chế độ **Thủ công (Không AI)** (`default_manual_script`) hoặc tự sửa trực tiếp `script.json` trên Web UI.
4. **Render Video (`work/` -> `final.mp4` -> `output/`)** — `core.pipeline.step_render_video`:
   - `media.audio.ensure_sfx`: sinh `sfx/pop.wav`, `sfx/ding.wav`, `sfx/whoosh.wav` nếu chưa có.
   - `media.audio.synthesize`: tạo file giọng đọc `work/voice_<md5>.mp3` theo `(voice, rate, voice_text)` và đo thời lượng bằng `ffprobe` (`duration = audio_dur + pad`).
     - Ghi qua file tạm, tự xóa cache rỗng/hỏng và retry Edge-TTS khi cần. VieNeu dùng runtime riêng; hệ thống giữ đúng engine/giọng người dùng chọn.
   - `media.scene_renderer.render`: dựng `work/body.mp4` (`1080x1920`, `30 fps`, RGB raw pipe vào `ffmpeg libx264`).
   - `media.audio.make_voice_track`: ghép các đoạn giọng đã pad theo đúng thời lượng từng cảnh thành `work/voice.wav`.
   - Tạo `work/intro.mp4` (`intro_stick.make_intro_stick` hoặc `intro.make_intro`) và `work/outro.mp4` (`outro.make_outro`) nếu có cấu hình.
   - `media.audio.final_mix`: trong 1 lần encode FFmpeg, nối `[intro, body, outro]`, chèn `voice.wav` (lệch `intro_d`), chèn các `sfx` (`whoosh` đầu cảnh chuyển, `ding` khi hiện `prop`, `pop` theo từng cụm `3` từ phụ đề), trộn nhạc nền `music/` có `sidechaincompress` theo giọng nói và `alimiter`.
   - Xuất `jobs/<slug>/final.mp4` và copy sang `output/<slug>.mp4` + `output/<slug>.txt`.

---

## 3. Schema `script.json`

```json
{
  "title": { "text": "Ngủ trưa 20 phút", "duration": 2.5, "style": "stick" },
  "outro": { "text": "Theo dõi thêm nhé!", "duration": 2.0 },
  "music": { "file": "music/bgm.mp3" },
  "scenes": [
    {
      "pose": "wave",
      "face": "surprised",
      "zoom": "in",
      "shake": true,
      "bg": "#FFF4E0",
      "move_x": 0.0,
      "prop": { "kind": "icon", "name": "question" },
      "sfx": true,
      "voice_text": "Lời thoại tiếng Việt cho cảnh này."
    }
  ],
  "caption": "Mô tả bài đăng",
  "hashtags": ["#shorts", "#nguoique"]
}
```

### Giá trị hợp lệ trong `core/checks.py`
- `title.style`: `"stick"` (người que đi vào & nhảy) hoặc `"simple"` (chữ tối giản); `title.text` tối đa 60 ký tự.
- `pose`: `"stand" | "wave" | "point" | "cheer" | "walk"` (`move_x` chỉ áp dụng khi `pose == "walk"`).
- `face`: `"happy" | "surprised" | "sad"`.
- `zoom`: `"in" | "out"`.
- `prop`: `null`, hoặc `{"kind": "number", "text": "<=4 ký tự"}`, hoặc `{"kind": "icon", "name": "question" | "check" | "warning"}`.
- `bg`: mã màu `#RRGGBB` hoặc rỗng (dùng bảng màu pastel mặc định).

---

## 4. Cấu hình & Nhà cung cấp AI

Cấu hình tập trung trong `core/config.py` (`Settings`), đọc `.env` và ghi đè bởi `settings.json`:

- **AI Providers (`ai_provider`)**:
  - `"anthropic"`: dùng SDK `anthropic`, đọc `ANTHROPIC_API_KEY` (mặc định `model_write="claude-sonnet-5-5"`, `model_review="claude-haiku-5-5"`).
  - `"openai_compatible"`: dùng SDK `openai`, hỗ trợ `OPENAI_API_KEY` và `OPENAI_BASE_URL` (tương thích OpenAI, Google Gemini OpenAI endpoint, DeepSeek, Ollama local...).
- **Xử lý lỗi AI**: Lỗi xác thực / thiếu credit / sai model ném `FatalAIError` và dừng ngay ở vòng retry của job để tránh gọi lặp vô ích.
- **Giọng đọc & thời lượng mặc định**: `default_voice="vi-VN-HoaiMyNeural"`, `default_rate="+0%"`, `min_sec=30`, `max_sec=60`, `words_per_sec=3.2`, `pad=0.4`, `bgm_vol=0.3`, `sfx_vol=0.5`.

---

## 5. Web Studio API (`web/server.py`)

- `GET /` — Giao diện Web Studio (`web/static/index.html`)
- `GET /api/health` — Kiểm tra `ffmpeg`, `ffprobe`, provider và trạng thái API key
- `GET /api/settings`, `PUT /api/settings` — Đọc/cập nhật cấu hình hệ thống
- `GET /api/topics` — Đọc danh sách ý tưởng từ `topics.txt`
- `GET /api/jobs`, `POST /api/jobs`, `POST /api/jobs/batch` — Liệt kê, tạo đơn (`full_auto` / `script_only` / `manual` / `draft`) và tạo hàng loạt
- `GET /api/jobs/{slug}`, `DELETE /api/jobs/{slug}` — Chi tiết job / xóa job
- `PUT /api/jobs/{slug}/script`, `/brief`, `/caption` — Lưu chỉnh sửa trực tiếp từ UI
- `POST /api/jobs/{slug}/run` — Chạy từng bước (`stage`: `"all" | "analyze" | "script" | "render"`)
- `GET /api/jobs/{slug}/events` — Stream log và tiến độ realtime (SSE)
- `GET /api/jobs/{slug}/video` — Stream/tải `final.mp4`
- `GET /api/outputs`, `GET /api/outputs/{filename}`, `DELETE /api/outputs/{filename}` — Quản lý video trong `output/`
- `GET /api/music`, `POST /api/music/upload`, `GET /api/music/{filename}`, `DELETE /api/music/{filename}` — Quản lý nhạc nền
- `GET /api/sfx`, `GET /api/sfx/{filename}`, `POST /api/sfx/regenerate` — Nghe thử & tạo lại SFX

---

## 6. Yêu cầu môi trường & Cách chạy

### Yêu cầu
- **Python 3.11+** (môi trường đã kiểm thử: Python 3.14)
- **FFmpeg & FFprobe** có sẵn trong `PATH`
- Font tiếng Việt trên Windows (`C:\Windows\Fonts\arialbd.ttf` hoặc `segoeui.ttf` — cấu hình trong `media/intro.py`)
- Cài dependency bằng `python -m pip install -r requirements.txt`; môi trường phát triển dùng `requirements-dev.txt`. VieNeu chạy trong runtime riêng ở `runtime/vieneu/`.

### Tải video lên Facebook Page

Điền `FB_PAGE_ID` và `FB_PAGE_TOKEN` vào `.env` (xem `.env.example`). Lệnh mặc định tạo bản nháp trên Page:

```powershell
python scripts/facebook_upload.py output/ten-video.mp4
```

Caption được đọc từ `output/ten-video.txt`; có thể chỉ định file khác bằng `--caption`. Chỉ dùng `--publish` khi muốn đăng ngay, hoặc `--schedule UNIX_SECONDS` để đặt lịch. Cần cài `requests` và `python-dotenv` trong môi trường Python đang chạy Studio.

Để xếp lịch hàng loạt vào 07:30, 12:30 và 20:00 (giờ Việt Nam), dùng:

Luồng **Tự động** từ ý tưởng đến video và lịch Facebook được hướng dẫn tại
`docs/07-tu-dong-end-to-end.md`.

```powershell
python scripts/schedule.py build
python scripts/schedule.py submit --dry-run
python scripts/schedule.py status
python scripts/schedule.py submit
```

Hàng đợi nằm tại `queue/posts.json` và được ghi sau từng video. `submit` chỉ xử lý video trong 30 ngày tới; Facebook giữ lịch sau khi nhận. Nếu trạng thái là `submitting` hoặc `needs_review`, kiểm tra video trong Meta Business Suite trước khi sửa hàng đợi để tránh đăng trùng. Có thể đặt `FB_AFFILIATE_LINE` trong `.env` để chèn dòng công bố vào đầu mô tả.

### Lệnh chạy
- **Mở giao diện Web Studio**:
  ```powershell
  python project\run_ui.py
  ```
  (hoặc `python project\pipeline.py --ui`, truy cập `http://127.0.0.1:8000`)
- **Chạy CLI 1 ý tưởng**:
  ```powershell
  python project\pipeline.py "Vì sao ngủ trưa 20 phút lại hiệu quả?"
  ```
- **Chạy CLI hàng loạt**:
  ```powershell
  python project\pipeline.py --file project\topics.txt
  ```
- **Chạy kiểm thử**:
  ```powershell
  python -m pytest -q -p no:cacheprovider
  ```
