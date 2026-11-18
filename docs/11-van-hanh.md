# Vận hành và nghiệm thu ShortForge Studio

Phạm vi hỗ trợ: một người dùng trên Windows, một tiến trình Studio phục vụ loopback, FFmpeg/FFprobe trong PATH, lưu dữ liệu trên ổ đĩa cục bộ. Đây chưa phải dịch vụ nhiều người dùng hoặc máy chủ Internet.

## Cài đặt

Từ thư mục project, dùng Python 3.11 trở lên; phiên nghiệm thu dùng Python 3.14.10.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python scripts/check_environment.py
.\.venv\Scripts\python run_ui.py --production
```

FFmpeg/FFprobe là công cụ hệ thống, không được cài bởi pip. Font Windows và tài nguyên trong assets/ cần được giữ. `requirements.txt` ghi lại phiên bản dependency chính từ môi trường đã kiểm tra, chưa phải lockfile của mọi dependency gián tiếp.

VieNeu dùng Python, dependency và model riêng trong `runtime/vieneu/`, cùng mã nguồn trong `vendor/vieneu/`. Runtime/model không nằm trong Git; khi chuyển máy cần mang theo bộ runtime đã cài, hoặc dùng quy trình đóng gói `scripts/bundle_vieneu.py` từ bản VieNeu hoạt động. Chỉ có clone repository là chưa đủ để chạy VieNeu offline.

Giữ `.env` và settings.json cục bộ. Không đưa chúng vào Git. Sau khi nhập cấu hình, chạy kiểm tra môi trường trước khi render.

## Chạy và dừng

`--production` tắt restart tự động và chỉ cho phép 127.0.0.1/localhost/::1. Các request có Host không hợp lệ hoặc yêu cầu ghi từ website khác bị từ chối. Đây không thay thế tài khoản đăng nhập cho một dịch vụ Internet.

Giữ mặc định một Studio worker. Không chạy đồng thời một lệnh CLI render và Studio trên cùng job. Trong cùng Studio, mỗi lần có một job render nặng; từng job vẫn dùng render_workers đã chọn, còn các job khác chờ lượt.

Dừng bằng Ctrl+C và chờ job đã nhận hoàn tất. Đóng cưỡng bức có thể ngắt xử lý. Lần khởi động sau, upload bị gián đoạn chuyển needs_review và render tự động bị ngắt chuyển failed. Không có thao tác tự đăng lại upload chưa rõ kết quả. Những upload có tiến trình chủ còn sống được giữ nguyên.

Khóa hàng đợi do hệ điều hành quản lý. File posts.lock còn tồn tại là bình thường; khóa sẽ tự nhả khi tiến trình chết, không cần xóa file bằng tay.

Phát triển giao diện: `python run_ui.py` giữ chế độ reload như trước. Không dùng chế độ này cho tác vụ dài đang cần hoàn thành ổn định.

## Sao lưu và khôi phục

Khi Studio đã dừng, sao lưu `.env`, settings.json, queue/, jobs/, output/ và tài nguyên tự thêm trong assets/, music/. Bảo vệ bản sao vì nó có thể chứa thông tin đăng nhập. Không cần sao lưu các thư mục `.test-tmp-*` hay Python cache.

Để khôi phục, dừng Studio, chép bản sao về đúng các thư mục tương ứng rồi chạy check_environment.py. Giữ cặp dữ liệu job/output và hàng đợi trong cùng một thời điểm sao lưu để tránh sai liên kết. Không sửa trạng thái needs_review thành pending trước khi kiểm tra Facebook.

Khi settings.json hỏng/sai kiểu dữ liệu, ứng dụng báo lỗi thay vì âm thầm ghi đè bằng mặc định. Khôi phục file từ bản sao hoặc sửa JSON tại máy.

## Kiểm tra và giới hạn nghiệm thu

```powershell
python -m pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pip check
python -m pytest -q -p no:cacheprovider
python scripts/check_studio_ui.py
```

Đã kiểm tra trong các phiên 17–18/11/2026:

- Cài dependency vào virtualenv mới từ requirements-dev.txt thành công, pip check không báo xung đột; 80/80 kiểm thử đạt cả trong môi trường hiện tại và môi trường mới.

- Khóa liên tiến trình được nhả sau khi process bị kill; cấu hình lỗi không bị ghi đè; tạo job đồng thời không ghi đè cùng thư mục.
- Upload nhạc thật và giả lỗi, giới hạn kích thước, JSON sai, bảo vệ origin/Host, phục hồi job và pipeline lỗi.
- CPU FFmpeg H.264/AAC, frame cream 1080×1920, thứ tự frame giữa 1/2 worker, thời lượng audio với/không có nhạc nền và xuất video hoàn chỉnh.
- VieNeu offline tạo âm thanh thật 2,16 giây; pipeline dùng audio cache đó xuất video 2,57 giây so với kế hoạch 2,56 giây.
- Chromium: sửa scene, kéo thả timeline, lưu script/metadata, đổi kiểu render, preview và giao diện mobile; không có pageerror.
- Facebook: đúng một bản nháp kiểm thử mới, ID 2284594082084166, remote trả video_status=ready, publish_status=draft và có thumbnail ưu tiên. Bản nháp này không được tự xóa hoặc đăng công khai.
- AI: SDK thật qua HTTP giả lập đã kiểm tra JSON, lỗi xác thực không lộ key và số lần retry hữu hạn. Ngày 18/11 đã tìm ra lỗi OPENAI_BASE_URL rỗng làm SDK tạo URL không có giao thức; đã sửa sang URL OpenAI mặc định và bổ sung regression test cho biến môi trường rỗng/khoảng trắng. Truy vấn metadata thật xác nhận key truy cập được gpt-4o-mini. Request sinh nội dung nghiệm thu cuối (64 token, retries=1, SDK retries=0, được người dùng xác nhận riêng) nhận HTTP 429 RateLimitError. Không gọi lặp lại; chưa thể chứng nhận sinh kịch bản bằng AI thật cho tới khi tài khoản/project hết bị giới hạn.

Nếu AI báo HTTP 429: kiểm tra Usage/Billing và Limits của đúng project API. Không suy đoán tài khoản hết tiền chỉ từ HTTP 429; mã này cũng có thể là giới hạn tốc độ. Không thêm retry vô hạn hoặc đổi key/provider tự động để vượt giới hạn. Kiểm tra lại sinh nội dung sau khi trạng thái tài khoản được xử lý.

Các phần chưa được chứng nhận: tích hợp AI thật đang chưa đạt; GPU/driver trên mọi máy; lịch đăng/công khai Facebook, TikTok, webhook bên ngoài; môi trường nhiều người dùng/Internet. Các giới hạn đó phải được kiểm tra theo môi trường đích trước khi gọi toàn bộ tích hợp là production-ready. Không suy từ bản nháp Facebook thành bảo đảm quyền đăng công khai hoặc đặt lịch.
