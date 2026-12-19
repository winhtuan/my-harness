# Phân tích hành vi

Mỗi dòng là số câu người dùng có cụm từ đó, sau khi gộp câu giống hệt. Chưa tự nâng thành quy tắc vì cụm từ còn nằm trong đề bài, không chỉ trong lời chê. Muốn chốt thì thêm id vào `overrides.json` khóa `promote`.

Tin người dùng duy nhất: 7851. Trong đó 7265 là lượt sau của phiên.
Độ dài p50 1297 ký tự, p90 7552 ký tự.

| Mã | Trạng thái | Lần | Phiên | Lượt sau | Tin cậy | Từ | Đến | Quy tắc |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| LP-LAM-LAI | candidate | 65 | 46 | 57 | medium | 2026-06-09 | 2026-12-19 | Khi bị yêu cầu làm lại, sửa đúng chỗ bị chê và giữ phần đã đúng. |
| LP-NGAN | candidate | 13 | 12 | 12 | medium | 2026-06-23 | 2026-11-09 | Trả lời ngắn, đi thẳng kết quả. Chỉ giải thích khi được hỏi. |
| LP-DON-GIAN | candidate | 11 | 4 | 11 | medium | 2026-07-01 | 2026-12-19 | Chọn cách ngắn nhất đang có sẵn trong codebase. Không thêm abstraction cho một chỗ dùng. |
| LP-DOC-CODE | candidate | 18 | 13 | 17 | medium | 2026-06-15 | 2026-12-19 | Đọc code tại chỗ sẽ sửa và chỗ gọi nó trước khi kết luận hoặc sửa. |
| LP-PHAM-VI | candidate | 32 | 19 | 32 | medium | 2026-06-11 | 2026-12-19 | Chỉ sửa file và hành vi nằm trong yêu cầu. |
| LP-NGHIEP-VU | candidate | 2 | 1 | 2 | low | 2026-12-18 | 2026-12-19 | Giữ hành vi nghiệp vụ hiện tại trừ phần được yêu cầu đổi. |
| LP-HARDCODE | candidate | 49 | 20 | 43 | medium | 2026-06-10 | 2026-11-04 | Không gắn cứng giá trị nghiệp vụ hoặc ngưỡng nếu nguồn cấu hình đã có. |
| LP-DEPENDENCY | candidate | 4 | 3 | 3 | medium | 2026-06-23 | 2026-06-24 | Không thêm dependency nếu thư viện chuẩn hoặc code trong repo làm được. |
| LP-TAI-SU-DUNG | candidate | 23 | 14 | 22 | medium | 2026-06-15 | 2026-12-19 | Dùng hàm, service hoặc pattern đang có trước khi viết mới. |
| LP-PRODUCTION | candidate | 11 | 5 | 11 | medium | 2026-10-21 | 2026-12-19 | Nêu rủi ro production khi đụng dữ liệu, migration, job hoặc cấu hình dùng chung. |
| LP-NGUYEN-NHAN | candidate | 9 | 6 | 9 | medium | 2026-06-16 | 2026-12-19 | Nói nguyên nhân rồi mới nói cách sửa, khi người dùng hỏi vì sao. |
| LP-BANG-CHUNG | candidate | 42 | 24 | 35 | medium | 2026-06-16 | 2026-12-19 | Khi kết luận về hành vi code, chỉ ra file và đoạn liên quan. |
| LP-TRUNG | candidate | 19 | 13 | 18 | medium | 2026-06-15 | 2026-12-19 | Xóa hoặc gộp code trùng trước khi thêm đường xử lý mới. |
| LP-TU-TIM | candidate | 1 | 1 | 1 | low | 2026-12-18 | 2026-12-19 | Tự đọc repo trước. Hỏi khi chỉ người dùng biết và không có trong code. |
