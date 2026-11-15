# Luồng Tự động: ý tưởng → video → lịch Facebook

Mở tab **Tự động** trong Studio, nhập mỗi ý tưởng trên một dòng, chọn
**Chỉ render** hoặc **Render và xếp lịch**, rồi bấm **Chạy một ý tưởng**
hoặc **Chạy danh sách**. Đăng tự động mặc định **TẮT** và cần xác nhận
trước khi bật. Danh sách trên 5 ý tưởng cũng cần xác nhận; gọi AI có thể
phát sinh chi phí theo nhà cung cấp.

## CLI

```powershell
python pipeline.py --auto "Vì sao ngủ trưa 20 phút hiệu quả?"
python pipeline.py --auto --file ideas.txt
python pipeline.py --auto --file ideas.txt --no-publish
python pipeline.py --auto --file ideas.txt --dry-run
python pipeline.py --auto "Ý tưởng nhập tay" --script script.json --no-publish
python pipeline.py --auto --resume
```

`--dry-run` chỉ in kế hoạch; không tạo job, gọi AI, render hoặc gửi Facebook.
`--resume` tiếp tục job tự động còn dở. Có thể tự đặt lịch chạy lệnh này
bằng Windows Task Scheduler; ứng dụng không tự cài tác vụ hệ thống.

## Trạng thái và cổng kiểm soát

```text
script:  draft → generated → checked → approved
                                 ↘ needs_review → approved/rejected
render:  pending → rendering → done/failed
publish: not_queued → queued → scheduled/failed/skipped
```

Mỗi job lưu `jobs/<slug>/state.json` bằng file tạm và thay thế nguyên tử,
cùng `log.jsonl` cho từng sự kiện. Job đã duyệt không gọi lại AI.
Video đã hoàn thành và có cùng hash caption không render lại.

| Cổng | Mặc định | Khi không đạt |
|---|---|---|
| Kịch bản | `validate_script` và `needs_review=false` | Chờ duyệt, không render |
| Đăng tự động | Tắt | Dừng sau render |
| Lịch | Tối đa 3 video/ngày, cách nhau ít nhất 2 giờ | Chuyển sang khung giờ kế tiếp |
| Nội dung | Chặn link rút gọn và từ khóa cấm; video affiliate cần `FB_AFFILIATE_LINE` | Dừng trước khi xếp lịch |
| Facebook | Cần Page ID và token trong `.env` | Báo thiếu cấu hình, không retry vô hạn |

Token không được trả về Web. Khi Facebook có phản hồi chắc chắn rằng token
sai/quyền thiếu, job chuyển `failed`. Khi kết quả upload không rõ (timeout
sau khi gửi, HTTP 5xx), bài chuyển `needs_review` trong hàng đợi và không
gửi lại tự động để tránh đăng trùng. Chỉ lỗi kết nối chưa thiết lập mới được
thử lại tối đa 3 lần. Kiểm tra Meta Business Suite trước khi tiếp tục.

## API

| Phương thức | Đường dẫn | Mẫu |
|---|---|---|
| POST | `/api/auto/run` | `{"ideas":["Ý tưởng A"],"mode":"render"}` → `{"job_ids":["..."]}` |
| GET | `/api/auto/jobs` | `{"jobs":[{"slug":"...","script":"approved","render":"done","publish":"not_queued",...}]}` |
| GET | `/api/auto/jobs/{slug}/events` | SSE tiến trình qua JobRunner |
| POST | `/api/auto/jobs/{slug}/resume`, `retry`, `approve`, `reject` | `{}` |
| GET | `/api/auto/status` | Trạng thái đăng, Facebook dạng boolean, hạn mức hôm nay |
| POST | `/api/auto/settings` | `{"auto_publish_enabled":false,"auto_max_posts_per_day":3,"auto_min_gap_hours":2}` |

Chạy test ngoại tuyến:

```powershell
python -m pytest tests/test_automation.py tests/test_posting.py -q --basetemp .test-tmp-auto -p no:cacheprovider
```

Facebook có thể thay đổi giới hạn lịch, quyền của token và thời gian xử lý
video. Cần xác nhận với Page thật trước khi dùng đăng tự động.
