# Lấy và kiểm tra Page token

Chỉ điền giá trị bí mật vào `.env`, không đưa vào hội thoại hay Git:

```ini
FB_APP_ID=
FB_APP_SECRET=
FB_PAGE_ID=
FB_USER_TOKEN=
FB_PAGE_TOKEN=
```

`FB_APP_SECRET` lấy ở Cài đặt > Cơ bản của ứng dụng Meta. `FB_USER_TOKEN` là **Mã người dùng** vừa tạo trong Graph API Explorer cho đúng App, có quyền `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, và đã chọn đúng Page khi cấp quyền. Không điền Page token vào trường User token.

Chạy:

```powershell
python scripts/setup_facebook_token.py
```

Script đổi User token sang dài hạn, tìm đúng Page, xác minh App, Page, quyền và `expires_at=0`, rồi mới cập nhật `FB_PAGE_TOKEN`. Script chỉ in thông tin kiểm tra, không in token. Nếu thông tin chưa hợp lệ, token đang lưu được giữ nguyên.

`expires_at=0` nghĩa là không có mốc hết hạn được khai báo; token vẫn có thể bị thu hồi khi quyền, tài khoản hoặc trạng thái ứng dụng thay đổi. Studio đọc lại `.env` ở mỗi lượt gửi và đồng bộ.
