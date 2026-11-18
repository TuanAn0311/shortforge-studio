# Giao diện Premium Studio — 18/11/2026

Frontend vẫn dùng HTML/CSS/JS thuần. Không thêm dependency hoặc thay đổi API.

## Hệ thống thiết kế

Token duy nhất nằm trong `web/static/styles.css`: nền xanh đen, surface phân tầng, màu nhấn vàng ấm, màu trạng thái, typography 10–32px, khoảng cách 4/8/12/16/24/32px, radius, shadow, focus và motion. `design.css` là lớp component trình bày cho các trang hiện có.

Desktop dùng sidebar 224px và thanh ngữ cảnh. Dưới 900px chuyển sang điều hướng ngang cuộn được và bố cục một cột. Sidebar hỗ trợ phím mũi tên, Home/End và khai báo hướng điều hướng phù hợp màn hình.

## Các nhóm đã nâng cấp

- Khung ứng dụng: icon SVG nội bộ, trạng thái tab, breadcrumb, shortcut tạo video và trạng thái hệ thống.
- Studio: tổng quan từ dữ liệu job hiện có, form/timeline/scene/preview đồng bộ, vùng chọn gọn hơn. Chưa tải được dữ liệu thì số liệu giữ dấu chờ, không hiển thị số giả.
- Editor cảnh: mặc định 1 cảnh/trang; chọn 2/3/5 hoặc tất cả. Điều hướng ở hai đầu, chọn timeline tự mở trang tương ứng, nội dung nhập giữ nguyên. Thêm/xóa/di chuyển cảnh tự chọn lại trang phù hợp.
- Thư viện và âm thanh: thẻ video/audio, tìm kiếm không trùng, lọc theo dữ liệu có thật, phân trang và chọn nhiều mục.
- Đăng bài và Tự động: panel theo bước, trạng thái, filter, disabled, empty state và CTA rõ ràng.
- Cài đặt: phân nhóm và thứ bậc tiêu đề, input/select/hint đồng nhất, bố cục tablet/mobile.
- Modal/toast: nền, border, nút nguy hiểm, focus, Esc, trạng thái loading và thông báo lỗi. Lỗi tải thư viện có nút thử lại và giữ dữ liệu hiện có.

## Kiểm tra

- `python -m pytest -q`: 85 passed.
- `python scripts/check_studio_ui.py`: sửa cảnh, kéo thả, lưu script/metadata, đổi kiểu render và preview đạt.
- `python scripts/check_premium_ui.py`: 6 trang × 5 chiều rộng (1440/1280/1024/768/390), không tràn ngang, không pageerror; kiểm tra lỗi tải/retry, modal Esc, mở form tạo video và thứ tự sidebar đạt.
- Cú pháp JS kiểm tra bằng Node. Các bộ kiểm tra trình duyệt dùng dữ liệu cô lập và không gọi AI/Facebook.

Ảnh chụp dùng dữ liệu kiểm thử, không phải dữ liệu Facebook đang hoạt động:

- [Studio desktop](ui-preview/studio-desktop.png)
- [Đăng bài desktop](ui-preview/posting-desktop.png)
- [Cài đặt mobile](ui-preview/settings-mobile.png)

Hai skill được yêu cầu ưu tiên (`frontend-skill`, `ui-ux-pro-max`) không tìm thấy trong các thư mục skill/plugin đã cài; không tự nhận đã áp dụng chúng. Chưa có nghiệm thu screen reader chuyên biệt hoặc chứng nhận WCAG cho toàn ứng dụng. Bản nâng cấp giao diện không thay đổi trạng thái nghiệm thu tích hợp AI thật đang gặp HTTP 429.
