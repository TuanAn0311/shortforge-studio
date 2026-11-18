# Kiểm tra chất lượng kịch bản

## File và thay đổi

- `ai/brain.py`: nguyên tắc nội dung cho cream, diễn giải tương đương cho visual/stick đúng schema; reviewer đánh giá mở đầu, nhịp cảm xúc, câu nhớ được, hành động trong 24 giờ, dữ kiện và gợi ý an toàn. Sửa ví dụ JSON visual và đồng bộ keyword tối đa 3 từ với validator.
- `core/checks.py`: `quality_problems(cfg, settings=None)` trả danh sách cảnh báo, không sửa cfg hoặc gọi mạng. `validate_script` vẫn chỉ trả lỗi kỹ thuật; `script_warnings` tổng hợp cảnh báo nội dung.
- `core/pipeline.py`: đưa cảnh báo vào feedback khi còn lượt, ghi log.jsonl và state.json nếu có; hết lượt lưu quality_warnings. Trước TTS, gỡ thẻ trong bản sao render khi engine/kiểu render không hỗ trợ, giữ nguyên kịch bản đã lưu.
- `core/automation.py`: giữ quality_warnings trong trạng thái tự động, bỏ retry bọc ngoài bước đã có retry để không nhân số lượt viết.
- `tests/test_quality.py`: kiểm thử offline các quy tắc, engine/mode, giữ kịch bản cũ, feedback và giới hạn lượt.
- `examples/quality-*.json`: hai ví dụ và kết quả kiểm tra tương ứng.

## Mức kiểm tra

Chỉ cảnh báo: mở đầu bignum/bars; thiếu hoặc nhiều câu nhớ được; câu nhớ được quá 12 từ/không nằm nguyên văn trong voice_text; CTA thiếu từ hành động/mốc thời gian; pose lặp hơn 3 cảnh; thiếu chú thích số liệu/gợi ý; thiếu card hỗ trợ cho chủ đề nhạy cảm; thời lượng dưới 30 hoặc trên 60 giây.

Chặn: thẻ cảm xúc quá 3/video, quá 1/cảnh, đặt giữa câu hoặc không thuộc danh sách hỗ trợ, khi VieNeu dùng cream/visual. Đây là các ràng buộc thẻ đã có trước nâng cấp; các tiêu chí biên tập mới không chặn kịch bản cũ.

Edge hoặc stick: cảnh báo thẻ và tự gỡ trước TTS. Không tự đổi engine hoặc giọng. Cảnh chỉ chứa thẻ, không có lời thoại thật, vẫn là lỗi kỹ thuật.

Các cảnh báo dựa vào layout chỉ dùng ở schema có layout tương ứng. Visual/stick không bị ép thêm quote/card hoặc mascot_pose không được renderer hỗ trợ; prompt yêu cầu câu nhớ được/gợi ý an toàn bằng lời nói tương đương.

`quality_warnings` là trường tùy chọn, không phải điều kiện bắt buộc cho script cũ. Cảnh báo chất lượng đơn thuần không tự đặt needs_review; quyết định needs_review của reviewer AI được giữ nguyên.

## Hai ví dụ

Với words_per_sec=3.2, pad=0.4, title/outro mỗi đoạn 2 giây:

- [Bản đạt](../examples/quality-good.json): 45,7 giây, quality_problems trả `[]`.
- [Bản cảnh báo](../examples/quality-warnings.json): 49,8 giây, có 6 cảnh báo: mở đầu bằng số; câu nhớ được dài; CTA thiếu việc/mốc; pose lặp; số thiếu chú thích; chủ đề nhạy cảm thiếu footer hỗ trợ.
- [Kết quả đầy đủ](../examples/quality-report.json).

## Giới hạn

Đây là kiểm tra quy tắc, không xác minh nguồn nghiên cứu, không chứng nhận đúng sai của số liệu, không chứng minh một câu có hành động thực sự chỉ vì chứa từ "thử"/"ghi"/"chọn". Prompt yêu cầu cả hành động và mốc thời gian; bộ kiểm tra nhẹ dùng điều kiện từ khóa như đặc tả.

Chất lượng tiếng Việt, mức hấp dẫn và nhịp cảm xúc cần xem bản AI sinh thật và nghe giọng thực tế. Phiên này chỉ kiểm tra offline bằng mock cho writer/reviewer, không gọi API AI hoặc tự sửa script trong jobs/.
