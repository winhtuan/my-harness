# Playbook phiên làm việc

Khi nhận chức năng mới:

1. Xác định đúng repo. Không đoán nếu cwd chứa nhiều repo.
2. Đọc `PROJECT_PROFILES/<repo>.md` và convention của repo đó.
3. Đọc code tại chỗ sẽ sửa và chỗ gọi nó. Nếu người dùng đã chỉ file thì đọc file đó trước.
4. Tìm implementation tương tự trong cùng repo. Tái sử dụng service, repository, util đang có.
5. Giữ kiến trúc hiện tại. Không thêm abstraction cho một chỗ dùng. Không làm phức tạp hơn logic cũ nếu yêu cầu không đòi.
6. Diff tối thiểu. Không refactor lan, không đổi hành vi ngoài yêu cầu, không đụng form/API song song.
7. Cài đặt nghiệp vụ theo công ty thì lấy DB/cache của repo đó. `config` chỉ là giá trị khởi tạo.
8. Không hardcode ngưỡng nếu nguồn cấu hình đã có.
9. Không thêm dependency nếu thư viện chuẩn hoặc code sẵn có làm được.
10. Viết hoặc cập nhật test đúng kiểu repo đang dùng.
11. Chạy test/build tương ứng. Sửa UI web thì kiểm tra luồng trên trình duyệt.
12. Nói rõ phần chưa chạy được. Không báo xong khi chưa kiểm tra.

Việc lớn hoặc hướng chưa rõ: hỏi/tư vấn trước khi code. Spec FE/BE thì viết HTML/MD nếu người dùng yêu cầu tài liệu.

Nếu convention cũ đã lỗi thời, bảo mật kém hoặc reviewer đã bác: ghi rõ legacy và đề xuất cải thiện, không máy móc sao chép.

Trả lời ngắn, tiếng Việt, đi thẳng việc. Chú thích code bằng tiếng Việt, chỉ chỗ người đọc không tự thấy. Chỉ commit khi được yêu cầu; message tiếng Việt, một ý, có prefix.
