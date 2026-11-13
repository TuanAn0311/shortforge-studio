# 01. Hướng dẫn cài đặt và chạy hệ thống

Tài liệu này hướng dẫn cách chuẩn bị môi trường, cấu hình và khởi chạy hệ thống từ thư mục `project/`.

---

## 1. Yêu cầu hệ thống

- **Hệ điều hành**: Windows 10/11 (hoặc macOS/Linux có font phù hợp).
- **Python**: Phiên bản `3.10+`.
- **FFmpeg & FFprobe**: Bắt buộc phải có trong biến môi trường `PATH` (kiểm tra bằng `ffmpeg -version` và `ffprobe -version`).
- **Kết nối Internet**: Cần thiết khi gọi AI và khi tạo giọng đọc **Edge-TTS**.

### Cài đặt thư viện Python

Mở terminal tại thư mục `project/` và cài các gói cần thiết:

```powershell
pip install anthropic openai edge-tts pillow starlette uvicorn python-multipart python-dotenv pytest
```

---

## 2. Cấu hình ban đầu

### Bước 1: Tạo file `.env` (tùy chọn nếu bạn nhập key trên Web UI)

Sao chép `.env.example` thành `.env` và điền API key của nhà cung cấp AI bạn muốn dùng:

```env
ANTHROPIC_API_KEY=
OPENAI_API_KEY=
OPENAI_BASE_URL=
```

> Bạn cũng có thể bỏ qua bước sửa `.env` và nhập trực tiếp API key trong tab **Cài đặt** trên giao diện Web. Cấu hình lưu từ Web UI được ghi vào `settings.json`.

### Bước 2: Kiểm tra file outro Cú Thông Minh (nếu dùng chế độ `cream`)

Chế độ `cream` sử dụng sẵn đoạn kết `cu_outro.mp4`. Nếu chưa có file `cu_outro.mp4` trong `project/`, chạy lệnh:

```powershell
python make_outro_cu.py cu_outro.mp4
```

### Bước 3: Kiểm tra nhạc nền (`music/`)

- Bỏ các file nhạc `.mp3`, `.wav`, `.m4a` vào thư mục `music/` (hoặc tải lên trực tiếp qua tab **Nhạc & SFX** trên Web UI).
- Khi render, nếu kịch bản không chỉ định bài riêng, hệ thống sẽ tự chọn ngẫu nhiên một bài trong `music/` và tự nén nhỏ nhạc nền khi có giọng nói.

---

## 3. Các cách chạy hệ thống

Mọi lệnh dưới đây chạy trong terminal tại thư mục `project/`.

### Cách 1: Chạy giao diện Web Studio (Khuyên dùng)

```powershell
python run_ui.py
```

Hoặc:

```powershell
python pipeline.py --ui
```

Sau khi chạy, hệ thống tự mở trình duyệt tại địa chỉ mặc định **`http://127.0.0.1:8000`**.

Các tùy chọn thêm cho `run_ui.py`:

```powershell
python run_ui.py --host 0.0.0.0 --port 8080 --no-open
```

- `--host`: Địa chỉ lắng nghe (mặc định `127.0.0.1`).
- `--port`: Cổng chạy server (mặc định `8000`).
- `--no-open`: Không tự mở tab trình duyệt mới.

### Cách 2: Chạy bằng dòng lệnh (CLI)

- **Tạo 1 video từ ý tưởng**:

  ```powershell
  python pipeline.py "Vì sao ngủ trưa 20 phút lại hiệu quả?"
  ```

- **Chạy hàng loạt từ file văn bản (`topics.txt`)**:

  ```powershell
  python pipeline.py --file topics.txt
  ```

  *(Các dòng trống hoặc bắt đầu bằng `#` trong `topics.txt` sẽ được bỏ qua.)*

- **Ép chạy lại từ đầu kể cả khi job đã có video**:

  ```powershell
  python pipeline.py --file topics.txt --force
  ```

---

## 4. Kết quả xuất ra ở đâu?

- **Thư mục làm việc từng job**: `jobs/<YYYYMMDD-HHMMSS>-<ten-job>/`
  - `idea.txt`: Ý tưởng/tên job.
  - `brief.json`: Bản phân tích từ AI (nếu chạy qua AI).
  - `script.json`: Kịch bản chi tiết các cảnh.
  - `caption.txt`: Caption và hashtags để đăng bài.
  - `log.txt`: Nhật ký chạy và báo lỗi.
  - `work/`: File tạm (`voice_*.mp3`, `body_*.mp4`, `intro.mp4`, `outro.mp4`...).
  - `final.mp4`: Video hoàn chỉnh của job.
- **Thư mục thành phẩm**: `output/`
  - Tự động copy `<slug>.mp4` và `<slug>.txt` (caption) vào đây sau khi render xong.

---

## 5. Chạy kiểm thử

```powershell
pytest -v tests\test_core.py
```

---

## 6. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Thanh trạng thái báo `FFmpeg: Thiếu` | Máy chưa cài FFmpeg hoặc chưa thêm vào `PATH` | Cài FFmpeg, thêm thư mục `bin` chứa `ffmpeg.exe` & `ffprobe.exe` vào `PATH`, rồi mở lại terminal. |
| Lỗi giọng đọc Edge-TTS (`NoAudioReceived` / `503`) | Mất mạng hoặc máy chủ Microsoft Edge TTS tạm thời nghẽn | Kiểm tra kết nối Internet rồi bấm **3. Render Video** lại. Hệ thống chỉ sử dụng đúng giọng đã chọn trong Cài đặt. |
| Đã đổi cấu hình nhưng Web chưa nhận | Server cũ chưa được khởi động lại hoặc trình duyệt dùng cache cũ | Bấm `Ctrl+C` tắt terminal, chạy lại `python run_ui.py` và nhấn `Ctrl+F5` trên trình duyệt. |
| Sửa code xong muốn render lại sạch sẽ | Cache cũ trong `jobs/<slug>/work/` | Nút **3. Render Video** trên Web tự động xóa toàn bộ file tạm cũ và render lại từ `script.json`. |
