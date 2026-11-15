# Giọng nói tích hợp trong ShortForge

Vào Cài đặt → Giọng đọc mặc định, chọn giọng trong nhóm **VieNeu · Trên máy** rồi Lưu. Có đủ 25 giọng cùng mô tả. Studio tự chạy CPU ONNX fp32, tối đa 4 luồng; không cần chạy ứng dụng VieNeu hay giữ repo clone bên ngoài.

## Thành phần nội bộ

- `vendor/vieneu/src`: SDK VieNeu và tiện ích gốc, gồm danh sách giọng.
- `vendor/vieneu/LICENSE`: giấy phép Apache-2.0 của upstream.
- `vendor/vieneu/UPSTREAM.json`: nguồn và commit đã đóng gói.
- `runtime/vieneu/python`: Python 3.12 cùng thư viện, chạy riêng với Python của Studio.
- `runtime/vieneu/huggingface/hub`: model CPU v3 Turbo và codec ONNX, chép thành file thật.

`runtime/` có dung lượng lớn và được bỏ qua trong Git. Khi chuyển ShortForge sang máy Windows x64 khác, cần chuyển cả `runtime/` và `vendor/`, không chỉ clone Git. Runtime này dành cho Windows x64, chưa phải bộ cài đa nền tảng. Mã bên thứ ba được giữ nguyên; phần kết nối nằm trong `media/vieneu_audio.py` và `scripts/vieneu_worker.py`.

## Âm thanh và cache

Model nạp một lần cho các cảnh chưa có cache, tiến trình kết thúc trước render video để giải phóng RAM. Tốc độ dùng FFmpeg `atempo` (-50% đến +100%). Cache phân biệt engine, giọng, tốc độ, nội dung và lựa chọn timing. Scene có thể thêm `voice` để ghi đè giọng mặc định.

Giọng dựng sẵn chạy offline sau khi đóng gói. Nếu thiếu runtime/model, khôi phục bộ đóng gói. Lip sync theo âm lượng WAV vẫn hoạt động; phụ đề dùng thời điểm ước lượng.

`faster-whisper` là tùy chọn nâng cao, chưa được đóng gói. Không bật `vieneu_word_timing` khi chưa cài thư viện và model vào runtime nội bộ. Chọn nhóm Edge-TTS sẽ dùng dịch vụ trực tuyến.

## Dành cho người bảo trì

`python scripts/bundle_vieneu.py <repo-đã-cài-CPU>` chép source, license, runtime và model cache vào ShortForge. Chỉ cần lúc chuẩn bị bộ phân phối; người dùng Studio không cần repo gốc. Giữ giấy phép upstream và các thư viện/model khi phân phối.
