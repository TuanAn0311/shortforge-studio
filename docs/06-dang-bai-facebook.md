# Đăng bài Facebook trong Studio

Mọi lượt upload mới (đăng ngay, bản nháp, đặt lịch, CLI và luồng tự động) gửi kèm ảnh cuối intro qua trường `thumb` của API Page Videos. Ảnh được trích trước đoạn fade-out ở 1080 px chiều ngang và lưu cache. Nếu không tạo được ảnh, upload dừng trước khi gửi. CLI có thể chọn ảnh khác bằng `--thumbnail path/to/cover.jpg`. Các bài đã upload trước khi có thay đổi này cần đổi ảnh bìa riêng trên Facebook; ảnh poster trong Studio không thay thế ảnh của bài cũ.

Tab **Đăng bài** dùng chung `queue/posts.json` với lệnh `scripts/schedule.py`.
Nút **Lên lịch trên Facebook** gửi video lên Meta ngay sau hộp thoại xác nhận,
kèm thời điểm đăng; khi Meta trả ID video, máy có thể tắt trước giờ đăng.
Nút **Chỉ lưu hàng đợi** chỉ ghi lịch trên máy và cần bấm **Gửi** sau đó.
Đặt `FB_PAGE_ID` và `FB_PAGE_TOKEN` trong `.env`; token không được đưa vào
HTML hay phản hồi API. Sau khi mở Studio, chọn video ở cột trái, đặt lịch đơn lẻ
hoặc hàng loạt, xem trước rồi lưu. Nút **Chạy thử** không gọi Facebook.
Nút **Gửi** mở hộp thoại xác nhận trước khi upload.

Giờ trên giao diện là `Asia/Ho_Chi_Minh`. API nhận ISO 8601 với offset
`+07:00`, tối thiểu 15 phút và tối đa 30 ngày kể từ lúc gọi. Những giới hạn
này là quy tắc an toàn của ShortForge; Meta có thể áp dụng giới hạn khác.

## API

| Phương thức | Đường dẫn | Kết quả |
|---|---|---|
| GET | `/api/posts/sources` | `{"sources":[{"filename":"a.mp4","duration_sec":42.1,"created_at":"...","caption_preview":"..."}]}` |
| GET | `/api/posts` | `{"posts":[{"idx":0,"video":"a.mp4","publish_at":"...","status":"pending",...}]}` |
| GET | `/api/posts/status` | `{"configured":false,"min_lead_min":15,"horizon_days":30,"timezone":"Asia/Ho_Chi_Minh"}` |
| POST | `/api/posts/preview` | Gửi `{"videos":["a.mp4"],"start_date":"2026-11-18","slots":["07:30","20:00"],"skip_weekends":true}`; nhận `{"rows":[...]}` |
| POST | `/api/posts/schedule` | Gửi `{"videos":["a.mp4"],"publish_at":["2026-11-18T20:00:00+07:00"]}`; nhận `{"created":[...],"errors":[]}` |
| POST | `/api/posts/submit` | `{"dry_run":true}` xem trước; `{"dry_run":false,"confirmed":true}` gửi |
| POST | `/api/posts/submit_selected` | `{"indices":[0,1],"confirmed":true}` chỉ gửi các bài đã chọn |
| POST | `/api/posts/publish_now` | `{"video":"a.mp4","confirmed":true}` đăng ngay |
| POST | `/api/posts/{idx}/reschedule` | `{"publish_at":"2026-11-19T20:00:00+07:00"}` |
| POST | `/api/posts/{idx}/retry`, `skip`, `restore` | Gửi `{}` |
| GET | `/api/posts/{idx}/caption`, `video` | Caption hoặc video trong `output/` |

Lỗi xác thực dữ liệu trả JSON `{"code":"too_soon","error":"Giờ đăng phải cách hiện tại ít nhất 15 phút."}`
với HTTP 400. Các bản ghi `submitting` hoặc `needs_review` không được
gửi lại tự động: kiểm tra trong Meta Business Suite trước khi sửa hàng đợi.
Nếu token đã từng được chia sẻ trong hội thoại, hãy tạo token mới.

## Kiểm tra

```powershell
python -m pytest tests/test_posting.py -q --basetemp .test-tmp-posting -p no:cacheprovider
node --check web/static/posting.js
```

Video gửi qua `/{page_id}/videos` là video Page thông thường. Reels cần
luồng API khác. Việc Facebook nhận lịch, quyền của token và thời gian xử lý
video chỉ xác nhận được khi thử với Page thực tế.
