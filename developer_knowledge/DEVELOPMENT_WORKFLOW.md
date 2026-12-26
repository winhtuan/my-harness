# Quy trình phát triển

Rút từ session và commit. Chỗ không có bằng chứng ghi Uncertain.

## 1. Nhận yêu cầu

- Người dùng mô tả triệu chứng hoặc hành vi mong muốn, thường kèm file/log.
- Hỏi lại điều kiện nghiệp vụ khi logic ca/GPS/công ty chưa rõ. Confirmed.
- Việc lớn thường hỏi tư vấn trước. Spec hay đi kèm ảnh hoặc file HTML cho FE. Confirmed.
- Không hardcode ngưỡng đã có trong cài đặt công ty, ví dụ 45 phút. Confirmed.

## 2. Khảo sát

- Đọc file được chỉ, rồi chỗ gọi. Confirmed từ session “đọc lại logic”.
- Với RailwayPatrol: xem setting công ty, Redis, command cron, JS bản đồ nếu đụng UI.

## 3. Tìm implementation tương tự

- Cảnh báo mới đi theo `PatrolAlertService` / docs API hiện có.
- HRM: copy pattern controller-repository-validator của module gần nhất.

## 4. Xác định ảnh hưởng

- RailwayPatrol: Android, speaker, bản đồ, cron có thể cùng một flag.
- HRM: FE và BE cùng đổi field/API.

## 5. Đề xuất rồi làm

- Session sendLocations: đề xuất trước, rồi mới sửa theo khung ca.
- Giữ giới hạn nghiệp vụ người dùng đã chốt (trần kết thúc sớm/lên ban muộn).

## 6. Thực hiện

- Diff nhỏ. Thêm test cùng PR khi đụng alert/setting (commit #31, #39, #41, #42).
- Migration khi thêm cột settings.

## 7. Tương thích

- Giữ copy cảnh báo cũ (`PatrolAlertTextBuilderTest` assert nguyên văn).
- Fallback Redis → DB → default.

## 8. Kiểm tra

- Chạy unit test liên quan. Confirmed có test trong commit.
- Hàm chính: session yêu cầu test chặt sendLocations.
- UI: user tự mở browser; rule hiện tại bắt kiểm tra luồng web.

## 9. Regression

- Probable: chạy lại test unit của module. Không thấy CI bắt buộc trên máy local.
- Uncertain: checklist regression toàn hệ thống.

## 10. Tài liệu và bàn giao

- Confirmed: viết HTML/MD cho luồng khó (sendLocations, API Android, bàn giao).
- Không commit nếu chưa được yêu cầu (rule hiện tại).

## Debug

- Đọc log Laravel / log speaker / logcat.
- Tái hiện bằng Postman hoặc curl.
- Phân biệt lỗi server và lỗi client (session WS 4005).
