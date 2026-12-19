# Lỗi lặp

Xếp theo số lượt nhắc sau khi đã có tin đầu tiên, rồi đến tổng số lần.

| Hạng | Mã | Lượt sau | Lần | Tác động đã thấy | Cách tránh |
| --- | --- | --- | --- | --- | --- |
| 1 | LP-LAM-LAI | 57 | 65 | Agent làm sai hoặc lệch yêu cầu nên bị yêu cầu làm lại. | Khi bị yêu cầu làm lại, sửa đúng chỗ bị chê và giữ phần đã đúng. |
| 2 | LP-HARDCODE | 43 | 49 | Giá trị đáng lẽ lấy từ cấu hình hoặc dữ liệu bị gắn cứng. | Không gắn cứng giá trị nghiệp vụ hoặc ngưỡng nếu nguồn cấu hình đã có. |
| 3 | LP-BANG-CHUNG | 35 | 42 | Kết luận không chỉ ra chỗ code chứng minh. | Khi kết luận về hành vi code, chỉ ra file và đoạn liên quan. |
| 4 | LP-PHAM-VI | 32 | 32 | Diff lan sang file hoặc việc không được giao. | Chỉ sửa file và hành vi nằm trong yêu cầu. |
| 5 | LP-TAI-SU-DUNG | 22 | 23 | Viết lại thứ đã có trong repo. | Dùng hàm, service hoặc pattern đang có trước khi viết mới. |
| 6 | LP-TRUNG | 18 | 19 | Thêm bản sao của logic đang có. | Xóa hoặc gộp code trùng trước khi thêm đường xử lý mới. |
| 7 | LP-DOC-CODE | 17 | 18 | Kết luận hoặc sửa khi chưa đọc code liên quan. | Đọc code tại chỗ sẽ sửa và chỗ gọi nó trước khi kết luận hoặc sửa. |
| 8 | LP-NGAN | 12 | 13 | Câu trả lời dài hơn mức người dùng muốn. | Trả lời ngắn, đi thẳng kết quả. Chỉ giải thích khi được hỏi. |
| 9 | LP-DON-GIAN | 11 | 11 | Giải pháp thêm lớp không cần cho việc đang làm. | Chọn cách ngắn nhất đang có sẵn trong codebase. Không thêm abstraction cho một chỗ dùng. |
| 10 | LP-NGUYEN-NHAN | 9 | 9 | Cách sửa được đưa ra mà chưa nói vì sao lỗi xảy ra. | Nói nguyên nhân rồi mới nói cách sửa, khi người dùng hỏi vì sao. |
| 11 | LP-DEPENDENCY | 3 | 4 | Thêm thư viện cho việc stdlib hoặc code sẵn có làm được. | Không thêm dependency nếu thư viện chuẩn hoặc code trong repo làm được. |
| 12 | LP-NGHIEP-VU | 2 | 2 | Sửa đổi làm đổi hành vi nghiệp vụ ngoài yêu cầu. | Giữ hành vi nghiệp vụ hiện tại trừ phần được yêu cầu đổi. |
| 13 | LP-TU-TIM | 1 | 1 | Hỏi lại điều đọc code hoặc tài liệu là ra, hoặc bịa nghiệp vụ. | Tự đọc repo trước. Hỏi khi chỉ người dùng biết và không có trong code. |

## Nhóm review lặp theo PR

Chưa có nhóm từ khóa nào của reviewer xuất hiện ở hai PR khác nhau.
