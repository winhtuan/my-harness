# Checklist trước khi gửi anh Thiên

## Quy tắc của tôi
- [ ] Trả lời ngắn, đi thẳng việc, không mở đầu xã giao.
- [ ] Diff tối thiểu. Không refactor hoặc đổi hành vi ngoài yêu cầu.
- [ ] Không thêm dependency nếu thư viện chuẩn hoặc code sẵn có làm được.
- [ ] Chú thích trong code viết bằng tiếng Việt, chỉ chỗ người đọc không tự thấy.
- [ ] Chỉ commit khi được yêu cầu. Message tiếng Việt, một ý, có prefix loại thay đổi.
- [ ] Sửa giao diện web thì phải kiểm tra luồng trên trình duyệt trước khi báo xong.
- [ ] Đã chỉ file thì đọc file đó trước, không đào cả repo.

## Reviewer đã nhắc từ hai lần
- [ ] Cài đặt nghiệp vụ theo từng công ty, lưu trong DB. File config chỉ là giá trị khởi tạo, không phải giá trị cứng dùng chung. (RP-CONG-TY, 3 nhận xét, 1 PR, candidate)
- [ ] Nhìn code ngay quanh chỗ sửa và theo convention đang có, gồm kiểu đặt tên. (RP-CONVENTION, 3 nhận xét, 1 PR, candidate)
- [ ] Không quét, tính hoặc vẽ lại toàn bộ GPS trên mỗi lần gọi nếu chỉ phần thay đổi là đủ. Nếu chưa làm được, nói rõ điểm khó. (RP-GPS-FULL, 3 nhận xét, 1 PR, candidate)

## Đối chiếu commit sau nhận xét
- 10 nhận xét, 8 mục theo file và chủ đề.
- [ ] PR #31 Partially fixed: .env.example. có commit sau chuyển cài đặt theo công ty sang DB; chưa đối chiếu từng dòng
- [ ] PR #31 Partially fixed: app/Services/PatrolAlertService.php. có commit sau chuyển cài đặt theo công ty sang DB; chưa đối chiếu từng dòng
- [ ] PR #31 Partially fixed: config/app.php. có commit sau chuyển cài đặt theo công ty sang DB; chưa đối chiếu từng dòng
- [ ] PR #31 Cannot verify: app/Console/Commands/CheckDeviationCommand.php. file đã đổi sau commit được review nhưng chưa chứng minh đúng lời nhận xét
- [ ] PR #31 Cannot verify: app/Http/Controllers/Back/SettingController.php. file đã đổi sau commit được review nhưng chưa chứng minh đúng lời nhận xét
- [ ] PR #31 Cannot verify: app/Http/Controllers/ApiRequest/ApiRequestcontroller.php. file đã đổi sau commit được review nhưng chưa chứng minh đúng lời nhận xét
- [ ] PR #42 Cannot verify: issue. không có commit được review
- [ ] PR #43 Cannot verify: issue. không có commit được review
- [ ] PR #43 Cannot verify: review. nhận xét không gắn file, có commit sau nhưng không biết commit nào xử lý
- [ ] PR #43 Cannot verify: review. nhận xét không gắn file, có commit sau nhưng không biết commit nào xử lý
