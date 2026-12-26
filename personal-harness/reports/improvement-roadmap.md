# Việc nên làm tiếp

## Giữ

- Trả lời ngắn, đi thẳng việc, không mở đầu xã giao.
- Diff tối thiểu. Không refactor hoặc đổi hành vi ngoài yêu cầu.
- Không thêm dependency nếu thư viện chuẩn hoặc code sẵn có làm được.
- Chú thích trong code viết bằng tiếng Việt, chỉ chỗ người đọc không tự thấy.
- Chỉ commit khi được yêu cầu. Message tiếng Việt, một ý, có prefix loại thay đổi.
- Sửa giao diện web thì phải kiểm tra luồng trên trình duyệt trước khi báo xong.
- Đã chỉ file thì đọc file đó trước, không đào cả repo.

## Agent phải tự kiểm trước khi báo xong

- Chưa có quy tắc log nào đủ ngưỡng. Vẫn tuân các quy tắc đã cấu hình.
- Cài đặt nghiệp vụ theo từng công ty, lưu trong DB. File config chỉ là giá trị khởi tạo, không phải giá trị cứng dùng chung. (RP-CONG-TY, 1 PR)
- Nhìn code ngay quanh chỗ sửa và theo convention đang có, gồm kiểu đặt tên. (RP-CONVENTION, 1 PR)
- Không quét, tính hoặc vẽ lại toàn bộ GPS trên mỗi lần gọi nếu chỉ phần thay đổi là đủ. Nếu chưa làm được, nói rõ điểm khó. (RP-GPS-FULL, 1 PR)

## Chưa kết luận

- Chưa đọc diff toàn bộ để kết luận naming, kích thước hàm, hay pattern thiết kế.
- Database hội thoại Antigravity chưa giải mã được.
- Một PR đã merge không được nâng thành quy tắc chung.

Xung đột cần người đọc: LP-NGAN và LP-KHONG-NGAN
