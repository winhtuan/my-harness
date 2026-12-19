# Cách viết code

## LP-DON-GIAN · candidate · medium

Chọn cách ngắn nhất đang có sẵn trong codebase. Không thêm abstraction cho một chỗ dùng.

- Lần: 11. Phiên: 4. Lượt sau: 11.
- Khi áp dụng: Người dùng chê thiết kế hoặc bảo làm đơn giản hơn.
- Ngoại lệ: Bài toán vốn đã có nhiều nhánh bắt buộc.
- Thấy từ 2026-07-01 đến 2026-12-19.

## LP-NGHIEP-VU · candidate · low

Giữ hành vi nghiệp vụ hiện tại trừ phần được yêu cầu đổi.

- Lần: 2. Phiên: 1. Lượt sau: 2.
- Khi áp dụng: Người dùng nhắc giữ nghiệp vụ.
- Ngoại lệ: không ghi
- Thấy từ 2026-12-18 đến 2026-12-19.

## LP-HARDCODE · candidate · medium

Không gắn cứng giá trị nghiệp vụ hoặc ngưỡng nếu nguồn cấu hình đã có.

- Lần: 49. Phiên: 20. Lượt sau: 43.
- Khi áp dụng: Người dùng nói hardcode hoặc yêu cầu chốt chỗ được phép gắn cứng.
- Ngoại lệ: Người dùng nói rõ chốt hardcode cho một giá trị.
- Thấy từ 2026-06-10 đến 2026-11-04.

## LP-DEPENDENCY · candidate · medium

Không thêm dependency nếu thư viện chuẩn hoặc code trong repo làm được.

- Lần: 4. Phiên: 3. Lượt sau: 3.
- Khi áp dụng: Người dùng từ chối thư viện mới.
- Ngoại lệ: không ghi
- Thấy từ 2026-06-23 đến 2026-06-24.

## LP-TAI-SU-DUNG · candidate · medium

Dùng hàm, service hoặc pattern đang có trước khi viết mới.

- Lần: 23. Phiên: 14. Lượt sau: 22.
- Khi áp dụng: Người dùng nhắc tận dụng code hiện có.
- Ngoại lệ: không ghi
- Thấy từ 2026-06-15 đến 2026-12-19.

## LP-TRUNG · candidate · medium

Xóa hoặc gộp code trùng trước khi thêm đường xử lý mới.

- Lần: 19. Phiên: 13. Lượt sau: 18.
- Khi áp dụng: Người dùng chỉ ra code thừa hoặc trùng.
- Ngoại lệ: không ghi
- Thấy từ 2026-06-15 đến 2026-12-19.
