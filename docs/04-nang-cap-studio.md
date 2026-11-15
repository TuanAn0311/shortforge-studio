# Studio: preview, timeline, mascot và xuất bản

Chạy `python run_ui.py`, vào **Kịch bản & Cảnh** của một job. Các thay đổi trong editor được dùng để xem trước ngay; bấm **Lưu kịch bản** hoặc **Lưu & Render** để lưu chúng.

## Xem trước và timeline

- Timeline hiển thị phần thân video, chưa gồm intro/outro. Kéo một khối lên khối khác để đổi thứ tự; bấm khối để chọn cảnh. Nút ↑/↓ vẫn dùng được bằng bàn phím.
- **Xem trước cảnh** tạo PNG 360×640 từ cùng bộ dựng khung hình 1080×1920 dùng cho video. Thanh trượt chọn thời điểm tính từ đầu cảnh.
- **Tự cập nhật khi chỉnh sửa** đợi 450 ms sau thay đổi rồi gửi yêu cầu preview. Các yêu cầu cũ được hủy phía trình duyệt; ảnh chỉ cập nhật từ yêu cầu mới nhất.
- Chưa render: thời gian lời thoại được ước tính từ tốc độ đọc trong Cài đặt. Sau render: dùng lại thời gian TTS nếu toàn bộ lời thoại, giọng, tốc độ và khoảng nghỉ còn khớp.
- Preview không gọi AI, TTS hay FFmpeg. Lần đầu phải nạp font, ảnh mascot và nền; độ trễ phụ thuộc layout và máy, không bảo đảm 100 ms cho mọi trường hợp.

Chọn **Kiểu đồ họa** để sửa bằng bộ điều khiển tương ứng: emoji/từ khóa, layout/mascot, hoặc người que. Có 19 layout nền kem; các trường nội dung của layout xuất hiện ngay bên dưới dropdown. Nội dung dạng danh sách nhập mỗi dòng một mục; cặp dữ liệu dùng dấu `|` theo nhãn hướng dẫn.

## Chuyển cảnh và phụ đề

**Cài đặt → Đồ họa & Hiệu năng** chọn chuyển cảnh mặc định và thời gian chuyển (0.05–1 giây). Có thể ghi đè theo video hoặc từng cảnh:

| Giá trị JSON | Hiệu ứng |
| --- | --- |
| `none` | Cắt cảnh |
| `whip_pan` | Lướt ngang |
| `zoom_blur` | Zoom và làm mờ |
| `slide_down` | Trượt xuống |

Chuyển cảnh nằm ở đầu cảnh mới, không cắt ngắn tổng video, không dịch thời gian lời thoại hay SFX. Cảnh đầu tiên không có chuyển cảnh. Thời gian chuyển thực tế được giới hạn tối đa bằng nửa thời lượng cảnh đó.

Phụ đề nền kem dùng WordBoundary từ Edge-TTS: từ đang đọc đổi màu và nảy lên tối đa khoảng 1.1×. Khi hết khoảng đọc của một từ, hiệu ứng hoạt động dừng; preview chưa có TTS chia đều thời gian để minh họa.

## Thêm mascot

Tạo pack bằng ảnh PNG hoặc WebP có nền trong suốt:

```text
assets/mascots/robot/
  meta.json                 # tùy chọn: {"name": "Robot Công Nghệ"}
  poses_norm/
    talk_normal.png
    talk_open.png
    teach_right.png
    blink.png               # tùy chọn
```

Cũng có thể đặt ảnh trong `poses/` hoặc ngay trong thư mục `robot/`. Khi trùng tên, `poses_norm/` được ưu tiên. Bấm **Quét lại mascot** trong Cài đặt. Mascot mặc định áp dụng cho kịch bản AI mới; **Mascot cho video** đổi toàn bộ cảnh cùng intro, và dropdown ở từng cảnh cho phép ghi đè.

- Pack mới được thu nhỏ vừa vùng 600×540, giữ tỷ lệ; nên chuẩn hóa các pose trên cùng canvas để nhân vật không nhảy vị trí.
- Trong khoảng WordBoundary, renderer dùng `<pose>_open` nếu có. Với pack cũ thiếu biến thể này, các pose `talk_*` vẫn có thể dùng `talk_open` làm dự phòng. Ngoài khoảng nói, giữ pose đã chọn.
- Bộ Cú Thông Minh có biến thể `<pose>_open.png` và `<pose>_blink.png` cho mỗi pose trong `assets/mascots/cu-thong-minh/variants/`. Renderer tự dùng biến thể miệng mở cho mọi pose trong khoảng WordBoundary và giữ nguyên pose gốc ở ngoài khoảng đó. Ảnh gốc nằm trong `poses_norm/`.
- Thêm `blink.png` hoặc `<pose>_blink.png` đã căn chỉnh để chớp mắt khoảng mỗi 3.7 giây, có độ lệch giữa các cảnh. Nhịp cố định giúp preview và render song song cho cùng kết quả.
- Thiếu pose: dùng `talk_normal`, sau đó ảnh đầu tiên có sẵn trong chính pack đó.
- Chọn **Không có mascot** để tắt. Mascot của video cũng áp dụng cho intro kiểu hook. Khi đổi khỏi Cú, UI bỏ outro mặc định `cu_outro.mp4`; outro được chỉ định rõ trong JSON vẫn được giữ theo kịch bản.

## Metadata và xuất tự động

AI viết kịch bản kèm `publishing`: ba tiêu đề A/B test, mô tả và hashtag ngành. Với kịch bản thủ công, hệ thống tạo metadata cơ bản từ tiêu đề/caption sẵn có; dùng nút **AI tạo 3 tiêu đề & mô tả** để viết lại bằng AI đã cấu hình.

```json
{
  "publishing": {
    "titles": ["Tiêu đề A", "Tiêu đề B", "Tiêu đề C"],
    "description": "Mô tả nội dung video và từ khóa liên quan.",
    "hashtags": ["#shorts", "#congnghe"]
  }
}
```

Sửa và lưu metadata cùng kịch bản. Nút **Tải metadata đã lưu** tải `metadata.json`. Sau render, thư mục output có ba file cùng tên: `.mp4`, `.txt`, `.metadata.json`. Hashtag là gợi ý theo nội dung; hệ thống không có nguồn dữ liệu xác nhận xu hướng thời gian thực.

Trong **Cài đặt → Xuất bản & Đồng bộ**:

1. Điền thư mục đồng bộ nếu muốn chép ba file sau mỗi render. Có thể trỏ vào thư mục Google Drive for desktop đã được đồng bộ trên máy. Tính năng này chép file cục bộ; Google Drive for desktop phụ trách tải lên.
2. Nếu cần thông báo, bật webhook và điền URL HTTPS. Chọn `JSON webhook` cho hệ thống tự động hóa của bạn hoặc `Discord` cho Discord incoming webhook. URL được ẩn khỏi API trả về UI; để trống khi lưu để giữ URL, hoặc chọn xóa để bỏ URL.
3. Điền địa chỉ Studio truy cập được từ nơi nhận thông báo để tạo link tải video. Không có địa chỉ này, payload JSON để trống `download_url`; Discord gửi tên file.

Webhook JSON gửi `event=video.rendered`, `job`, `filename`, `download_url`, `metadata`. Discord gửi tiêu đề/link và tắt mention. Không tải MP4 lên webhook. Chức năng chỉ gửi khi được bật; render lại sẽ gửi thông báo mới. Lỗi đồng bộ/webhook được lưu trong `export_status.json` và hiển thị dưới editor metadata, còn video vẫn giữ nguyên. Webhook không tự thử lại để tránh gửi trùng thông báo.

Luồng này áp dụng cho cả render một job và batch. Chưa tích hợp OAuth để đăng trực tiếp YouTube/TikTok hay upload qua Google Drive API.

## GPU và nhiều tiến trình

Trong **Cài đặt → Đồ họa & Hiệu năng**:

- **CPU · libx264**: lựa chọn mặc định.
- **Tự động**: thử NVENC, QSV, AMF, rồi dùng CPU nếu không có GPU khả dụng.
- **NVIDIA / Intel / AMD**: chọn encoder cụ thể. Nếu encode thử không thành công, báo lỗi và yêu cầu kiểm tra thiết bị/driver hoặc chọn CPU/Tự động.
- **Kiểm tra GPU**: thực sự encode một frame 1080×1920 với từng encoder; kết quả được cache cho phiên server. Khởi động lại server sau khi cài driver hoặc đổi FFmpeg để kiểm tra lại.
- **Số tiến trình vẽ song song**: 1–4, dùng `multiprocessing` với chế độ `spawn` trên Windows. Mỗi tác vụ tạo hai frame, hàng đợi giới hạn theo số tiến trình; pipe sang FFmpeg theo thứ tự gốc. Máy ít RAM nên giữ 1.

Encoder đã chọn áp dụng cho thân video và bước ghép xuất cuối. Các intro/outro tạo riêng vẫn dùng encoder CPU hiện có. Tăng tốc mã hóa không tăng tốc toàn bộ công việc Pillow; mức cải thiện cần đo trên máy và layout thực tế.

Cache TTS theo nội dung/giọng/tốc độ được giữ khi render lại. Thay đổi kịch bản, tùy chọn dựng hình hoặc mascot làm mất hiệu lực cache video trung gian để tránh tái sử dụng hình cũ.

## API và kiểm thử

| Endpoint | Chức năng |
| --- | --- |
| `GET /api/mascots` | Quét pack mascot và danh sách layout |
| `GET /api/encoders` | Kiểm tra encoder bằng encode thử |
| `POST /api/jobs/{slug}/preview` | Body: `{ "script": {...}, "scene": 0, "time": 0.8 }`; trả PNG và header nguồn thời gian |
| `POST /api/jobs/{slug}/metadata` | Tạo metadata bằng AI từ script gửi lên, chưa lưu vào job |
| `GET /api/jobs/{slug}/metadata` | Tải metadata đã lưu |

```powershell
python -m pytest -q -p no:cacheprovider --basetemp=.test-tmp-initial
python scripts/check_studio_ui.py
```

Kiểm tra trình duyệt cần Playwright và Chromium có sẵn, dùng job riêng trong `.test-artifacts/`, không gọi AI/TTS hoặc webhook thật. Nó kiểm tra sửa scene, preview, kéo thả, lưu metadata, đổi chế độ và chụp ảnh desktop/mobile. Bộ pytest kiểm tra thêm tính nhất quán frame song song, cache timing, pack mascot, chọn encoder, metadata/webhook giả lập và xuất MP4 bằng FFmpeg thật với âm thanh test cục bộ.

Tham khảo tùy chọn encoder: [FFmpeg Codecs](https://ffmpeg.org/ffmpeg-codecs.html). Cấu trúc webhook Discord theo [Discord Webhook Resource](https://github.com/discord/discord-api-docs/blob/main/developers/resources/webhook.mdx).
