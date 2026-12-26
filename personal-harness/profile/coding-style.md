# Cách viết code

## LP-DON-GIAN · pending_review · high

Chọn cách ngắn nhất đang có sẵn trong codebase. Không thêm abstraction cho một chỗ dùng.

- Lần: 5. Phiên: 5. Lượt sau: 5.
- Khi áp dụng: Người dùng chê thiết kế hoặc bảo làm đơn giản hơn.
- Ngoại lệ: Bài toán vốn đã có nhiều nhánh bắt buộc.
- Thấy từ 2026-04-21 đến 2026-09-29.

## LP-HARDCODE · pending_review · high

Không gắn cứng giá trị nghiệp vụ hoặc ngưỡng nếu nguồn cấu hình đã có.

- Lần: 53. Phiên: 24. Lượt sau: 46.
- Khi áp dụng: Người dùng nói hardcode hoặc yêu cầu chốt chỗ được phép gắn cứng.
- Ngoại lệ: Người dùng nói rõ chốt hardcode cho một giá trị.
- Thấy từ 2026-06-10 đến 2026-12-25.

## LP-DEPENDENCY · pending_review · high

Không thêm dependency nếu thư viện chuẩn hoặc code trong repo làm được.

- Lần: 7. Phiên: 5. Lượt sau: 6.
- Khi áp dụng: Người dùng từ chối thư viện mới.
- Ngoại lệ: không ghi
- Thấy từ 2026-06-23 đến 2026-12-25.

## LP-TAI-SU-DUNG · pending_review · high

Dùng hàm, service hoặc pattern đang có trước khi viết mới.

- Lần: 16. Phiên: 16. Lượt sau: 16.
- Khi áp dụng: Người dùng nhắc tận dụng code hiện có.
- Ngoại lệ: không ghi
- Thấy từ 2026-06-15 đến 2026-12-25.

## LP-TRUNG · pending_review · high

Xóa hoặc gộp code trùng trước khi thêm đường xử lý mới.

- Lần: 14. Phiên: 11. Lượt sau: 13.
- Khi áp dụng: Người dùng chỉ ra code thừa hoặc trùng.
- Ngoại lệ: không ghi
- Thấy từ 2026-06-15 đến 2026-12-11.
