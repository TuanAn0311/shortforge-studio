# Luồng dữ liệu và các tối ưu

- Đầu vào JSON thủ công được kiểm tra trước khi tạo job. Script đã duyệt được kiểm tra lại trước render; cache video dựa vào cả hash script và caption.
- Render dùng engine hiện có. Khi xuất, caption và metadata được copy trước; video được copy qua file tạm rồi thay thế file đích, tránh thư viện đọc file chưa hoàn tất.
- Thời lượng video được cache trong RAM (tối đa 512 file), khóa cache gồm đường dẫn, thời gian sửa và dung lượng. File thay đổi sẽ được đọc lại bằng ffprobe.
- Web và CLI dùng chung submit_one: lưu trạng thái submitting dưới khóa, nhả khóa trước upload, rồi lấy khóa để lưu kết quả. Bài submitting không được gửi lần hai.
- Đăng ngay và đặt lịch dùng chung bước gửi và phân loại lỗi. Kết quả thiếu ID được coi là chưa rõ, cần kiểm tra Page.
- API trạng thái tự động chuyển đọc hàng đợi sang thread để không chặn event loop. Player giữ nguyên nguồn khi lựa chọn video không thay đổi.

Kiểm tra ngoại tuyến:

```powershell
python -m pytest tests/test_posting.py tests/test_automation.py -q --basetemp .test-tmp-refactor -p no:cacheprovider
node --check web/static/posting.js
python scripts/schedule.py submit --dry-run
```

Các tối ưu này giảm công việc đọc metadata và thời gian giữ khóa; chưa có benchmark tốc độ render thực tế trên CPU/GPU của máy.
