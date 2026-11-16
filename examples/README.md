# Kịch bản mẫu

`hoc-don-mot-dem-vieneu.json` là kịch bản cream 10 cảnh nhập từ tài liệu người dùng, có các thẻ `[cười]`, `[thở dài]`, `[hắng giọng]` trong `voice_text`.

Bản đã chỉnh chỉ còn hai thẻ: `[cười]` ở đầu cảnh 1 và `[thở dài]` ở đầu cảnh 2. Hệ thống kiểm tra tối đa 3 thẻ/video, 1 thẻ/cảnh, chỉ đặt trước câu đầu tiên. Vi phạm sẽ được báo lỗi để sửa, không tự di chuyển hay xóa thẻ trong lời thoại gốc. Tránh thẻ ở cảnh số liệu, định nghĩa và câu hỏi dài là hướng dẫn biên tập trong prompt, không phải quy tắc đo bằng máy.

Chọn một giọng VieNeu trong Cài đặt, sau đó nhập JSON trong Studio hoặc tab Tự động để sử dụng. Các thẻ được giữ khi gửi tới VieNeu, lọc khỏi phụ đề, caption và publishing. Với Edge-TTS, thẻ được bỏ trước khi tạo giọng. Thẻ khác ngoài ba thẻ trên bị báo lỗi kiểm tra.

Kịch bản ước tính khoảng 79 giây theo cấu hình hiện tại; thời lượng thật phụ thuộc giọng và tốc độ đọc. Thẻ cảm xúc của VieNeu vẫn là tính năng thử nghiệm: cần nghe lại trước khi đăng. Chưa tạo audio hoặc render video từ file mẫu này.
