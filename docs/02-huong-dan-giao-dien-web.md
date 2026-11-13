# 02. Hướng dẫn sử dụng giao diện Web Studio

Sau khi chạy `python run_ui.py` và truy cập `http://127.0.0.1:8000`, bạn sẽ thấy giao diện gồm **thanh điều hướng trên cùng** và **4 tab chức năng chính**.

---

## 1. Thanh trên cùng (Topbar)

- **4 Tab điều hướng**:
  - `Studio & Jobs`: Tạo video mới, chỉnh sửa kịch bản, theo dõi tiến trình và xem trước video.
  - `Thư viện Output`: Quản lý, xem lại và tải xuống tất cả video đã xuất trong thư mục `output/`.
  - `Nhạc & SFX`: Tải lên/xóa nhạc nền và nghe thử hiệu ứng âm thanh.
  - `Cài đặt`: Cấu hình AI, giọng đọc mặc định, thời lượng và âm lượng.
- **Chỉ báo trạng thái (góc phải)**:
  - `FFmpeg: OK` (xanh lá): Hệ thống đã nhận diện FFmpeg/FFprobe.
  - `AI: ... ✓`: Đã có API key cho nhà cung cấp AI đang chọn.

---

## 2. Tab 1: Studio & Jobs

Giao diện chia làm **3 cột**:

### Cột trái — Tạo video mới & Danh sách Jobs

#### A. Tạo đơn (1 video)
Nhập ý tưởng vào ô văn bản, rồi chọn một trong 3 nút:
1. **Chạy AI → Video**: Chạy tự động từ A–Z (Phân tích Brief → Viết & duyệt kịch bản → Tạo giọng đọc → Render video).
2. **Chỉ tạo Kịch bản**: Chỉ chạy AI tạo Brief và Kịch bản để bạn xem/sửa trước khi bấm Render.
3. **Thủ công (Không AI)**: Tạo ngay một kịch bản mẫu không tốn token AI để bạn tự điền lời thoại và xuất video.

#### B. Chế độ `+ Hàng loạt`
Bấm **`+ Hàng loạt`** ở góc phải khung *Tạo video mới* để chuyển giữa 2 chế độ:

1. **Tab `Ý tưởng (AI)`**:
   - Nhập mỗi dòng một ý tưởng (hoặc bấm **Nạp từ topics.txt**).
   - Bấm **Chạy hàng loạt** để đưa toàn bộ vào hàng đợi AI → Video.
2. **Tab `Nhiều Script (JSON)`** *(Render hàng loạt không qua AI)*:
   - Bấm **+ Nhập nhiều Script** để mở cửa sổ nhập nhiều kịch bản, hoặc bấm **Chọn nhiều file `.json`** để nạp trực tiếp nhiều file kịch bản cùng lúc.
   - Trong cửa sổ **Thêm nhiều Script để Render hàng loạt**, bạn có 3 cách thêm kịch bản:
     - **Chọn nhiều file `.json`**: Mỗi file có thể chứa 1 object kịch bản hoặc 1 mảng nhiều kịch bản.
     - **Dán nhanh JSON**: Dán mảng `[{...}, {...}]` hoặc nhiều object `{...}` nối tiếp vào ô dán rồi bấm **Nạp vào danh sách ↓**.
     - **+ Thêm ô Script mới** hoặc **+ Thêm mẫu Cream**: Tạo thêm ô nhập thủ công ngay trong danh sách.
   - Mỗi ô kịch bản hiển thị ngay trạng thái kiểm tra (chế độ, số cảnh, thời lượng ước tính hoặc lỗi cú pháp nếu có) và cho phép đặt **Tên job / Ý tưởng** riêng.
   - Tích chọn **Tự động Render ngay** (mặc định bật) rồi bấm **Tạo & Render hàng loạt** — hệ thống sẽ tạo toàn bộ job và tự động xếp hàng render lần lượt.

#### C. Danh sách Jobs
- Dùng ô tìm kiếm để lọc nhanh theo tên hoặc slug.
- Nhãn trạng thái:
  - `Nháp`: Mới tạo khung job.
  - `Có brief`: Đã có `brief.json`.
  - `Có kịch bản`: Đã có `script.json`, sẵn sàng render.
  - `Đang chạy`: Đang xử lý ngầm (AI hoặc Render).
  - `Xong`: Đã có `final.mp4`.
  - `Lỗi`: Quá trình chạy gặp lỗi (xem chi tiết ở tab **Nhật ký**).

---

### Cột giữa — Không gian làm việc Job

#### Thanh tiêu đề Job & Nút thao tác
- **1. Brief**: Chạy lại bước AI phân tích ý tưởng (`brief.json`).
- **2. Kịch bản AI**: Chạy lại bước AI viết & kiểm duyệt kịch bản (`script.json`).
- **3. Render Video**: Dùng `script.json` hiện tại để tạo giọng đọc, dựng hình và xuất `final.mp4`.
- **Xóa**: Xóa toàn bộ thư mục của job đang chọn (không xóa được khi job đang chạy).
- Khi job đang chạy, thanh tiến trình màu cam sẽ cập nhật **% và bước hiện tại theo thời gian thực**.

#### 3 Sub-tab chỉnh sửa
1. **Kịch bản & Cảnh**:
   - **Công cụ đầu bảng**:
     - `Ước tính: ...s` & `... cảnh`: Tự tính lại theo số từ bạn đang gõ.
     - `JSON thô`: Chuyển qua lại giữa giao diện điền từng ô và trình sửa JSON trực tiếp (rất hữu ích với chế độ `cream` hoặc `visual`).
     - `Mẫu có sẵn`: Tạo khung kịch bản mẫu nếu job chưa có kịch bản.
     - `Lưu kịch bản`: Lưu thay đổi vào `script.json`.
     - `Lưu & Render`: Lưu thay đổi rồi chạy render ngay.
   - **Thông tin chung**: Tiêu đề Intro, Thời lượng Intro (`0` = bỏ qua Intro), Kiểu Intro (`stick` / `simple`), Chữ Outro, Thời lượng Outro (`0` = bỏ qua Outro), và chọn Nhạc nền riêng (hoặc để tự động ngẫu nhiên).
   - **Danh sách cảnh**: Sửa lời thoại (`voice_text`), đổi vị trí lên/xuống (`↑`/`↓`), xóa (`✕`), thêm cảnh mới (`+ Thêm cảnh`), chỉnh tư thế/biểu cảm/camera/màu nền/hiệu ứng rung & SFX.
2. **Brief & Caption**:
   - Chỉnh sửa hoặc bấm **Copy** nhanh nội dung đăng bài (`caption.txt`).
   - Chỉnh sửa trực tiếp `brief.json` nếu muốn AI viết lại kịch bản theo brief mới.
3. **Nhật ký**:
   - Xem toàn bộ lịch sử chạy (`log.txt`) theo thời gian thực để theo dõi tiến độ hoặc kiểm tra nguyên nhân lỗi.

---

### Cột phải — Xem trước Video & Tốc độ tải về

- Phát thử video `9:16` trực tiếp sau khi render xong, kèm thông tin dung lượng & thời lượng ước tính.
- **Tùy chọn tốc độ tải về** (ô chọn ngay cạnh nút **Tải MP4**):
  - Các mức hỗ trợ: `0.75x`, `1.0x (Gốc)`, `1.1x`, `1.25x`, `1.5x`, `1.75x`, `2.0x`.
  - Khi đổi tốc độ, trình phát xem trước sẽ đổi tốc độ phát ngay lập tức để bạn nghe thử.
  - Khi bấm **Tải MP4**:
    - Nếu chọn `1.0x (Gốc)`: tải trực tiếp file gốc không tốn thời gian xử lý.
    - Nếu chọn tốc độ khác (ví dụ `1.25x`): server tự tua nhanh/chậm đồng bộ cả hình và tiếng bằng FFmpeg (và cache lại cho lần tải sau), tải về file có tên `<slug>_1.25x.mp4`.

---

## 3. Tab 2: Thư viện Output

- Liệt kê tất cả video thành phẩm trong thư mục `output/` kèm caption đi kèm.
- Trên mỗi thẻ video:
  - Xem trước video trực tiếp.
  - Chọn **tốc độ tải về** (`0.75x` – `2.0x`) ở dropdown cạnh nút **Tải xuống** để nghe thử và tải bản MP4 đúng tốc độ mong muốn.
  - Bấm **Xóa** để xóa file `.mp4` và `.txt` khỏi `output/` (không làm mất thư mục job gốc trong `jobs/`).

---

## 4. Tab 3: Nhạc & SFX

- **Nhạc nền (`music/`)**: Bấm **+ Tải nhạc lên** (`.mp3`, `.wav`, `.m4a`), nghe thử trực tiếp hoặc xóa các bài không dùng.
- **Hiệu ứng âm thanh (`sfx/`)**: Nghe thử `pop.wav`, `ding.wav`, `whoosh.wav` hoặc bấm **Tạo lại SFX mặc định** để sinh lại bộ âm thanh chuẩn.

---

## 5. Tab 4: Cài đặt

- **Cấu hình AI**:
  - Chọn **Anthropic (Claude)** hoặc **OpenAI-compatible** (có sẵn preset nhanh: `OpenAI`, `Gemini`, `DeepSeek`, `Ollama Local`).
  - Nhập API Key mới (để trống nếu muốn giữ nguyên key đã lưu), `Base URL`, `Model Viết`, `Model Duyệt`, số lần thử lại tối đa.
- **Giọng nói, Thời lượng & Âm thanh**:
  - **Giọng đọc mặc định**: Hệ thống **chỉ sử dụng đúng giọng bạn chọn tại đây** (không tự chuyển sang giọng khác):
    - `vi-VN-HoaiMyNeural` — Hoài My (Nữ - Miền Bắc)
    - `vi-VN-NamMinhNeural` — Nam Minh (Nam - Miền Bắc)
    - `en-US-JennyNeural` — Jenny (English US - Female)
    - `en-US-GuyNeural` — Guy (English US - Male)
  - **Tốc độ giọng**: Nhập theo định dạng Edge-TTS như `+0%`, `+10%`, `-5%`.
  - **Thời lượng tối thiểu / tối đa (giây)**, **Tốc độ ước tính (từ/giây)**, **Khoảng nghỉ sau mỗi cảnh (giây)**.
  - **Âm lượng nhạc nền** & **Âm lượng hiệu ứng SFX** (`0.0` – `1.0`).
- Nhớ bấm **Lưu cấu hình** ở góc dưới bên phải sau khi thay đổi.
