# Tạo biến thể mascot Cú Thông Minh

Bộ mascot có 23 tư thế gốc trong `assets/mascots/cu-thong-minh/poses_norm/` và 46 biến thể `*_blink`, `*_open` trong `variants/`. Mỗi biến thể cần giữ đúng tư thế, đạo cụ, kính, vị trí trên canvas và nền trong suốt để video không bị nhảy hình.

## Prompt tham chiếu

Sử dụng **ảnh gốc của chính tư thế cần sửa** làm ảnh tham chiếu. Tạo lại cả nhân vật ở độ phân giải tối thiểu 1024×1024, rồi căn về canvas 540×540.

```text
Full-body 3D sticker illustration of the same cute owl professor as the reference image. Keep the exact character identity, body pose, wing gestures, held props, round gold-rim glasses, brown feathers, cream chest, black graduation cap with gold tassel, black academic robe with gold trim, red tie, colors, proportions, lighting, silhouette and square-canvas placement. Soft studio lighting, clean matte finish, sharp details, truly transparent background. One complete character, no text, no halo, no extra limbs, no cropped elements.
```

Thêm một câu biểu cảm:

- `blink`: `Both eyes gently closed in a natural blink, smooth curved eyelids inside the same glasses, no pupils visible; keep the original beak and mouth expression.`
- `open`: `Beak open mid-sentence with a small natural inner mouth; keep the original eyes and emotion.`

Tránh: khuôn mặt hoặc kính khác nhân vật gốc, tay thừa, đạo cụ đổi loại, mép cắt, nền trắng giả trong suốt, viền màu và bóng đổ khác bộ ảnh gốc.

Với công cụ có seed/IPAdapter, có thể cố định seed và dùng ảnh tham chiếu ở trọng số khoảng 0,7–0,85. Công cụ tạo ảnh tích hợp hiện dùng cho bộ này không có các nút chỉnh đó; độ khớp được kiểm tra bằng căn đặc trưng ảnh và so đường viền sau khi sinh.

## Quy trình đang dùng trong dự án

1. Lưu mỗi ảnh độ phân giải cao tại `assets/mascots/cu-thong-minh/sources/full_regen/<pose>_<kind>.png`.
2. Chạy `python scripts/apply_full_mascot_regen.py` để làm sạch viền trong suốt, căn ảnh, kiểm tra độ lệch và tạo ảnh ứng viên 540×540.
3. Xem ảnh ứng viên trong `sources/normalized_regen/`. Khi đạt yêu cầu, chạy `python scripts/apply_full_mascot_regen.py --apply` để sao lưu và thay thế ảnh trong `variants/`.

Script yêu cầu ít nhất 50 điểm khớp, sai khác tỉ lệ dưới 4%, dịch chuyển dưới 15 px và độ trùng đường viền trên 90%. Các tư thế vốn đã mở miệng hoặc nhắm mắt dùng chính ảnh gốc cho trạng thái tương ứng để tránh rung hình. Ảnh biến thể cũ được lưu tại `sources/variants_before_full_regen/`.

## Kiểm tra bằng mắt

Renderer ở chế độ `cream` đọc biên độ của `voice.wav` theo từng frame để chọn ảnh `*_open`; khi im lặng, nó dùng ảnh tư thế gốc và nháy mắt theo chu kỳ khoảng 3,7 giây. Nếu không có WAV (ví dụ xem trước), renderer dùng nhịp từ trong kịch bản. Tham số `THRESHOLD` và `MIN_HOLD` nằm trong `media/lipsync.py`.

Nếu cần sửa biến thể bằng ComfyUI, chạy `python scripts/make_mouth_masks.py`. File `masks/open/<pose>.png` và `masks/blink/<pose>.png` là mặt nạ trắng trên nền đen, cùng canvas 540×540; ảnh `debug/<pose>.png` cho thấy vùng miệng được chọn. Trong ComfyUI, dùng ảnh ở `poses_norm/` cùng mask tương ứng với `VAE Encode (for Inpainting)`, checkpoint, `KSampler`, `VAE Decode` và `Save Image`. Đặt denoise khoảng 0,45–0,55, giữ seed cố định và kiểm tra kết quả trước khi thay PNG trong `variants/`.

- Đặt ảnh gốc và biến thể cạnh nhau ở cỡ 540 px: vị trí kính, đầu, tay, đạo cụ và chân phải gần như trùng.
- Phóng to vùng kính, mắt, mỏ và viền nhân vật: không có đường nối, chấm màu lạc hoặc quầng trắng.
- Kiểm tra PNG có nền trong suốt thật và không bị mất phần đầu hay đạo cụ.
- Kiểm tra các biến thể nhắm mắt vẫn giữ biểu cảm miệng cũ; các biến thể mở miệng vẫn giữ biểu cảm mắt cũ.
