# Rà soát UI/UX Studio — 16/11/2026

Phạm vi đọc: index.html, styles.css, app.js, design.js, automatic.js, posting.js, list-tools.js, web/server.py, web/posting_routes.py và web/auto_routes.py. API và nghiệp vụ được giữ nguyên.

## Vấn đề phát hiện trước khi sửa

| Nhóm | Vị trí | Ảnh hưởng | Ưu tiên |
|---|---|---|---|
| Điều hướng | app.js, handler nav-btn | Vào lại Cài đặt tải lại dữ liệu, có thể mất giá trị chưa lưu | Cao |
| Màu và kiểu chữ | styles.css :root và design.css :root | Hai bộ token cùng tên, khó kiểm soát giao diện | Cao |
| Thành phần | app.js, btnDeleteJob và data-del-output | confirm gốc không đồng nhất với hộp thoại đăng bài | Cao |
| Thành phần | app.js, data-del-music | Xóa nhạc ngay khi bấm, thiếu xác nhận hậu quả | Cao |
| Trạng thái | app.js toast | Lỗi biến mất sau 3,5 giây, không có nút đóng | Cao |
| Form | index.html, ideaInput/jobSearch và các nhãn cạnh trường | Placeholder thay nhãn; nhãn chưa liên kết trường | Cao |
| Truy cập | app.js renderJobsList | Thẻ job chỉ thao tác được bằng chuột | Cao |
| Responsive | design.css, studio-grid | Từ 701–900px vẫn chia nhiều cột | Cao |
| Danh sách | list-tools.js, pageSizeInput | Giá trị mặc định 6/8 không có trong dropdown | Trung bình |
| Phản hồi | app.js, các luồng gửi bất đồng bộ | Loading chủ yếu đổi chữ; spinner chưa đồng nhất | Trung bình |
| Trạng thái rỗng | app.js và automatic.js | Một số danh sách chỉ có thông báo, chưa có CTA | Trung bình |
| Form | app.js và posting.js | Kiểm tra nghiệp vụ thường báo toast, chưa gắn lỗi cạnh từng trường | Trung bình |
| Phân cấp | index.html, các vùng thao tác render/xuất bản | Nhiều nút primary trong một workspace | Trung bình |
| Danh sách | list-tools.js | Chưa có sắp xếp; phân trang vẫn dựng toàn bộ DOM | Thấp |

## Nhóm 1 — Xác nhận và thông báo

File: app.js và ui-accessibility.js mới.

Trước: xác nhận gốc cho job/video, nhạc xóa ngay. Sau: hộp thoại dùng chung, nội dung hậu quả bằng textContent, nút Hủy đứng trước, Esc đóng, focus vào Hủy và trả về nút gọi. Không thêm framework.

Toast có role theo loại, nút đóng, lỗi hiện 12 giây, thành công 5 giây. Tạm dừng thời gian khi hover hoặc focus để người dùng có thời gian đọc.

## Nhóm 2 — Nền thiết kế và truy cập

File: styles.css, design.css, design.js, ui-accessibility.js, index.html.

Chuyển định nghĩa token gốc về styles.css, thêm thang khoảng cách và cỡ chữ; bỏ :root trùng ở design.css. Các giá trị CSS cũ chưa được thay toàn bộ bằng token.

Thêm nhãn hiển thị cho trường có placeholder nhưng thiếu nhãn, liên kết label đứng trước trường, aria-label cho nút icon và aria-modal cho dialog. Job có focus và Enter/Space. Lỗi validation HTML hiện cạnh trường, liên kết aria-describedby và không xóa nội dung nhập.

Bố cục dưới 900px chuyển một cột. Trạng thái disabled dùng chữ sáng và nền riêng thay opacity. Chưa đo toàn bộ tổ hợp màu bằng công cụ WCAG; không khẳng định đã chứng nhận AA toàn giao diện.

## Nhóm 3 — Điều hướng và phân trang

File: app.js và list-tools.js.

Không tải lại cài đặt đã có chỉ vì chuyển tab. Thêm 6/8 vào lựa chọn số mục để khớp mặc định các danh sách. Tìm kiếm, lựa chọn nhiều trang và hợp đồng API giữ nguyên.

## Kiểm tra

- Node kiểm tra cú pháp app.js, design.js và ui-accessibility.js thành công.
- Pytest toàn bộ: 80 passed; một cảnh báo quyền ghi cache Windows. Lần chạy đầu không tạo được thư mục tạm mặc định; chạy lại bằng `python -m pytest -q --basetemp=./.pytest_tmp_ui` thành công.
- Trình duyệt Chromium qua Playwright trên ứng dụng đang chạy: 6 tab ở 1280px và 390px đều không tràn ngang; không có pageerror; Esc đóng dialog. Đây là kiểm tra tự động trình duyệt, chưa phải kiểm tra thị giác thủ công hay bằng screen reader.
- Chưa có bộ test unit frontend trong dự án; không thêm framework.

## Việc còn lại

- Chuẩn hóa mọi giá trị CSS rải rác theo token; cần làm lần lượt để tránh thay đổi vị trí canvas/editor ngoài ý muốn.
- Spinner và skeleton nhất quán cho tất cả luồng, CTA cho mọi trạng thái rỗng, sắp xếp danh sách.
- Ánh xạ lỗi nghiệp vụ từ từng handler sang trường nhập; hiện mới có validation HTML dùng chung.
- Rà lại hành động primary theo từng workspace và bảo toàn bản nháp caption khi nguồn đăng bài được tải lại.
- Kiểm tra thị giác thủ công, bàn phím toàn bộ màn hình và tương phản từng trạng thái bằng công cụ đo. Không thay đổi API để hoàn thành những mục này.

Không ghi thông tin đăng nhập hoặc giá trị .env trong báo cáo.
