# Phân tích hành vi

Mỗi dòng là số câu người dùng có cụm từ đó, sau khi gộp câu giống hệt. Chưa tự nâng thành quy tắc vì cụm từ còn nằm trong đề bài, không chỉ trong lời chê. Muốn chốt thì thêm id vào `overrides.json` khóa `promote`.

Tin người dùng duy nhất: 13196. Trong đó 11604 là lượt sau của phiên.
Độ dài p50 176 ký tự, p90 6070 ký tự.

| Mã | Trạng thái | Lần | Phiên | Lượt sau | Tin cậy | Từ | Đến | Quy tắc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| LP-LAM-LAI | pending_review | 73 | 54 | 65 | high | 2026-04-22 | 2026-12-25 | Khi bị yêu cầu làm lại, sửa đúng chỗ bị chê và giữ phần đã đúng. |
| LP-NGAN | conflicting | 21 | 19 | 18 | high | 2026-06-23 | 2026-12-25 | Trả lời ngắn, đi thẳng kết quả. Chỉ giải thích khi được hỏi. |
| LP-DON-GIAN | pending_review | 5 | 5 | 5 | high | 2026-04-21 | 2026-09-29 | Chọn cách ngắn nhất đang có sẵn trong codebase. Không thêm abstraction cho một chỗ dùng. |
| LP-DOC-CODE | pending_review | 21 | 17 | 20 | high | 2026-04-23 | 2026-12-25 | Đọc code tại chỗ sẽ sửa và chỗ gọi nó trước khi kết luận hoặc sửa. |
| LP-PHAM-VI | pending_review | 30 | 18 | 30 | high | 2026-06-11 | 2026-11-05 | Chỉ sửa file và hành vi nằm trong yêu cầu. |
| LP-HARDCODE | pending_review | 53 | 24 | 46 | high | 2026-06-10 | 2026-12-25 | Không gắn cứng giá trị nghiệp vụ hoặc ngưỡng nếu nguồn cấu hình đã có. |
| LP-DEPENDENCY | pending_review | 7 | 5 | 6 | high | 2026-06-23 | 2026-12-25 | Không thêm dependency nếu thư viện chuẩn hoặc code trong repo làm được. |
| LP-TAI-SU-DUNG | pending_review | 16 | 16 | 16 | high | 2026-06-15 | 2026-12-25 | Dùng hàm, service hoặc pattern đang có trước khi viết mới. |
| LP-KIEM-TRA | pending_review | 3 | 3 | 1 | low | 2026-08-17 | 2026-12-23 | Đối chiếu lại điều kiện, nhánh và dữ liệu trước khi báo xong. |
| LP-PRODUCTION | pending_review | 5 | 5 | 5 | medium | 2026-10-21 | 2026-12-22 | Nêu rủi ro production khi đụng dữ liệu, migration, job hoặc cấu hình dùng chung. |
| LP-NGUYEN-NHAN | pending_review | 7 | 6 | 6 | high | 2026-06-16 | 2026-12-25 | Nói nguyên nhân rồi mới nói cách sửa, khi người dùng hỏi vì sao. |
| LP-BANG-CHUNG | pending_review | 32 | 25 | 26 | high | 2026-06-16 | 2026-12-25 | Khi kết luận về hành vi code, chỉ ra file và đoạn liên quan. |
| LP-TRUNG | pending_review | 14 | 11 | 13 | high | 2026-06-15 | 2026-12-11 | Xóa hoặc gộp code trùng trước khi thêm đường xử lý mới. |
| LP-TU-TIM | pending_review | 2 | 2 | 1 | low | 2026-04-15 | 2026-07-17 | Tự đọc repo trước. Hỏi khi chỉ người dùng biết và không có trong code. |
| LP-TEST | insufficient | 1 | 1 | 1 | low | 2026-12-22 | 2026-12-22 | Chạy kiểm tra tương ứng với phần sửa trước khi báo xong. Nói rõ phần chưa chạy được. |
| LP-COMMIT-VI | pending_review | 5 | 3 | 4 | high | 2026-04-15 | 2026-10-07 | Khi được yêu cầu commit, viết message tiếng Việt, một ý, có prefix loại thay đổi. |
| LP-KHONG-NGAN | conflicting | 9 | 8 | 7 | high | 2026-03-30 | 2026-12-18 | Viết đủ nguyên nhân, bằng chứng hoặc các bước khi người dùng yêu cầu chi tiết. |
