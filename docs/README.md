# Tài liệu ShortForge Studio

Chào mừng bạn đến với bộ tài liệu hướng dẫn sử dụng **ShortForge Studio (Automation Video AI Draw)** — hệ thống tự động tạo video ngắn dọc **9:16 (`1080×1920`, `30 fps`)** hỗ trợ 3 phong cách hình ảnh (`cream` mascot Cú Thông Minh, `visual` thẻ hình & từ khóa, `stick` người que).

---

## Mục lục tài liệu

| Tài liệu | Nội dung chính | Đối tượng |
|---|---|---|
| [01. Hướng dẫn chạy hệ thống](01-huong-dan-chay-he-thong.md) | Cài đặt môi trường, cấu hình API key, chạy Web Studio & CLI, xử lý lỗi thường gặp | Người cài đặt & vận hành |
| [02. Hướng dẫn sử dụng giao diện Web](02-huong-dan-giao-dien-web.md) | Hướng dẫn chi tiết từng tab, tạo đơn/hàng loạt, thêm nhiều Script JSON, chỉnh sửa cảnh, chọn tốc độ tải video | Người dùng thao tác hằng ngày |
| [03. Cấu trúc kịch bản JSON (`script.json`)](03-cau-truc-kich-ban-json.md) | Định dạng JSON cho 3 chế độ (`cream`, `visual`, `stick`), danh sách pose mascot và mẫu copy nhanh | Người viết kịch bản hàng loạt |
| [04. Nâng cấp Studio](04-nang-cap-studio.md) | Preview cảnh, timeline kéo thả, nhiều mascot, metadata, đồng bộ/webhook, GPU và render song song | Người dùng & vận hành |
| [Hướng dẫn AI viết script](../HUONG_DAN_AI_VIET_SCRIPT.md) | File độc lập gửi cho bất kỳ AI nào: prompt đầu vào, hợp đồng JSON, 19 layout, pose và kịch bản mẫu hoàn chỉnh | Người dùng AI viết kịch bản |

---

## Luồng làm việc nhanh (3 bước)

1. **Khởi động Web Studio**: Chạy `python run_ui.py` từ thư mục `project/` và mở `http://127.0.0.1:8000`.
2. **Tạo video**:
   - **Có AI**: Nhập ý tưởng (hoặc danh sách ý tưởng) → AI tự phân tích `brief.json`, viết & duyệt `script.json`, tạo giọng đọc và xuất video.
   - **Không cần AI (nhanh, chủ động 100%)**: Dùng **Thủ công (Không AI)** hoặc **+ Hàng loạt → Nhiều Script (JSON)** để nạp nhiều kịch bản JSON và render hàng loạt.
3. **Xem trước & Tải về**: Chọn tốc độ video mong muốn (`1.0x`, `1.25x`, `1.5x`...) ở khung **Xem trước Video** hoặc **Thư viện Output** rồi bấm **Tải MP4 / Tải xuống**.
