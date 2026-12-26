# Lỗi lặp

Xếp theo số lượt nhắc sau khi đã có tin đầu tiên, rồi đến tổng số lần.

| Hạng | Mã | Lượt sau | Lần | Tác động đã thấy | Cách tránh |
| --- | --- | --- | --- | --- | --- |
| 1 | LP-LAM-LAI | 65 | 73 | Agent làm sai hoặc lệch yêu cầu nên bị yêu cầu làm lại. | Khi bị yêu cầu làm lại, sửa đúng chỗ bị chê và giữ phần đã đúng. |
| 2 | LP-HARDCODE | 46 | 53 | Giá trị đáng lẽ lấy từ cấu hình hoặc dữ liệu bị gắn cứng. | Không gắn cứng giá trị nghiệp vụ hoặc ngưỡng nếu nguồn cấu hình đã có. |
| 3 | LP-PHAM-VI | 30 | 30 | Diff lan sang file hoặc việc không được giao. | Chỉ sửa file và hành vi nằm trong yêu cầu. |
| 4 | LP-BANG-CHUNG | 26 | 32 | Kết luận không chỉ ra chỗ code chứng minh. | Khi kết luận về hành vi code, chỉ ra file và đoạn liên quan. |
| 5 | LP-DOC-CODE | 20 | 21 | Kết luận hoặc sửa khi chưa đọc code liên quan. | Đọc code tại chỗ sẽ sửa và chỗ gọi nó trước khi kết luận hoặc sửa. |
| 6 | LP-NGAN | 18 | 21 | Câu trả lời dài hơn mức người dùng muốn. | Trả lời ngắn, đi thẳng kết quả. Chỉ giải thích khi được hỏi. |
| 7 | LP-TAI-SU-DUNG | 16 | 16 | Viết lại thứ đã có trong repo. | Dùng hàm, service hoặc pattern đang có trước khi viết mới. |
| 8 | LP-TRUNG | 13 | 14 | Thêm bản sao của logic đang có. | Xóa hoặc gộp code trùng trước khi thêm đường xử lý mới. |
| 9 | LP-KHONG-NGAN | 7 | 9 | Câu trả lời ngắn bỏ mất phần người dùng cần. | Viết đủ nguyên nhân, bằng chứng hoặc các bước khi người dùng yêu cầu chi tiết. |
| 10 | LP-DEPENDENCY | 6 | 7 | Thêm thư viện cho việc stdlib hoặc code sẵn có làm được. | Không thêm dependency nếu thư viện chuẩn hoặc code trong repo làm được. |
| 11 | LP-NGUYEN-NHAN | 6 | 7 | Cách sửa được đưa ra mà chưa nói vì sao lỗi xảy ra. | Nói nguyên nhân rồi mới nói cách sửa, khi người dùng hỏi vì sao. |
| 12 | LP-DON-GIAN | 5 | 5 | Giải pháp thêm lớp không cần cho việc đang làm. | Chọn cách ngắn nhất đang có sẵn trong codebase. Không thêm abstraction cho một chỗ dùng. |
| 13 | LP-COMMIT-VI | 4 | 5 | Commit message không theo quy ước ngôn ngữ của người dùng. | Khi được yêu cầu commit, viết message tiếng Việt, một ý, có prefix loại thay đổi. |
| 14 | LP-KIEM-TRA | 1 | 3 | Logic được giao chưa được đối chiếu với code. | Đối chiếu lại điều kiện, nhánh và dữ liệu trước khi báo xong. |
| 15 | LP-TU-TIM | 1 | 2 | Hỏi lại điều đọc code hoặc tài liệu là ra, hoặc bịa nghiệp vụ. | Tự đọc repo trước. Hỏi khi chỉ người dùng biết và không có trong code. |
| 16 | LP-TEST | 1 | 1 | Báo hoàn thành khi chưa kiểm tra hành vi. | Chạy kiểm tra tương ứng với phần sửa trước khi báo xong. Nói rõ phần chưa chạy được. |

## Nhóm review lặp theo PR

Chưa có nhóm từ khóa nào của reviewer xuất hiện ở hai PR khác nhau.
