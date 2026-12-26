# Hồ sơ người phát triển

Nguồn: Git local, session Grok trên máy này, review GitHub RailwayPatrol, source thực tế. Máy có nhiều tác giả. Không gộp thành một người.

## Ai xuất hiện trong Git

| Repo | Tác giả commit gần đây | Ghi chú |
| --- | --- | --- |
| RailwayPatrol | Nguyễn Minh Tuấn / winhtuan (PR #31–#43), trước đó Thien | PR do winhtuan, review lehuuthien2 |
| adonis-hrm, hrm-fe-v2, tuan-duong-android, patrol_speaker | Thien | Commit message tiếng Việt hoặc Anh |
| CountingPeopleOnTrain | lanthe2905, Thien | Repo đếm người trên tàu |
| Các repo PHP/Flutter cũ | nhiều email | Phần lớn dừng trước 2024 |

Hồ sơ dưới đây mô tả **cách làm việc lặp lại trên máy**, không suy diễn tính cách.

## Coding philosophy

- Confirmed: ưu tiên sửa đúng chỗ, giữ hành vi nghiệp vụ ngoài phạm vi yêu cầu. Session HRM: “bạn nhầm rồi… revert”, “sao lại xoá view quản lý file”.
- Confirmed: đọc source trước khi kết luận. Session RailwayPatrol hỏi điều kiện tàu gần, TTL active, fallback Redis.
- Confirmed: hàm chính phải đúng. Session sendLocations: “nó mà sai thì tất cả các hàm khác là vô nghĩa”.
- Confirmed: thích tài liệu HTML/MD làm hợp đồng FE/BE và bàn giao (sendLocations, API Android, spec HRM).
- Confirmed: chống over-engineer; giữ logic cũ nếu đã đủ, không vẽ thêm lớp.

## Engineering principles

- Confirmed (reviewer + code sau PR #39): cài đặt theo từng công ty, lưu DB + Redis. `.env`/`config/app.php` là mặc định khởi tạo.
- Confirmed: không hardcode khi đã có setting. `SettingRepository::defaultAttributes` lấy `config('app.settings.*')` rồi DB ghi đè.
- Confirmed trên source: comment tiếng Việt ở chỗ không hiển nhiên (`PatrolAlertService`, `CacheSettingService`). Trong session user, yêu cầu “comment tiếng Việt” ít khi nói thẳng → Probable từ log, Confirmed từ rule hiện tại.
- Commit tiếng Việt: Confirmed trên PR RailwayPatrol gần đây và rule hiện tại; session user ít khi nhắc ngôn ngữ commit.

## Software design philosophy

- RailwayPatrol / HRM: Controller mỏng dần, logic vào Service + Repository. Confirmed trên code mới; controller cũ như `ApiRequestcontroller` vẫn dày.
- Tái sử dụng service hiện có: `PatrolAlertService`, `SettingRepository`, `CacheSettingService`, `Map`.
- HRM Adonis: controller → repository → validator; tên file snake_case tiếng Việt không dấu.

## Problem-solving approach

- Confirmed: hỏi lại điều kiện nghiệp vụ trước khi chốt (ca làm việc, GPS dồn batch, TTL tín hiệu tuần đường).
- Confirmed: debug bằng log thiết bị, curl, Postman, browser console. Không chỉ đọc code.
- Confirmed: khi agent làm sai phạm vi thì yêu cầu revert phần sai, giữ phần đúng.
- Confirmed: phạm vi hẹp — không đụng form/API song song, không sửa bước chưa được giao.
- Confirmed: HRM đối chiếu Excel/DB với code; Android ẩn tham số kỹ thuật khỏi UI người dùng.
- Confirmed: việc lớn thường hỏi tư vấn trước; spec hay kèm ảnh “làm như hình”.

## Common implementation patterns

- Feature mới RailwayPatrol: migration + Setting model/repository + service + controller/view + lang vn/en + unit test Redis giả.
- Cảnh báo: Redis state + Event/WebSocket + poll API fallback.
- Speaker/Android: bám API docs trong `RailwayPatrol/docs`.

## Refactoring philosophy

- Confirmed: refactor khi được yêu cầu (PR #41 xóa popup). Không tự ý dọn controller cũ.
- Legacy còn tồn tại: `ApiRequestcontroller`, `MapSeviceTest`, hằng số trong controller.

## Quality standards

- RailwayPatrol: unit test PHPUnit + một file `node:test` cho map flags. Có Feature suite trong phpunit.xml nhưng thư mục Feature trống.
- HRM: unit + integration Adonis, cập nhật test khi đổi công thức lương.
- patrol_speaker: không thấy test tự động.
- tuan-duong-android: có vài unit test Robolectric, phủ mỏng.
- UI web: rule hiện tại yêu cầu kiểm tra trình duyệt. Trong mẫu session user, lời “mở browser” không lặp lại rõ → Uncertain nếu chỉ dựa log; vẫn làm theo rule hiện tại.

## Giao tiếp

- Tin nhắn ngắn, tiếng Việt, viết tắt (`k`, `dc`, `t`).
- Yêu cầu agent trả lời ngắn, có bằng chứng file.
- Phân biệt: reviewer lehuuthien2 nhắc convention/công ty/GPS; người làm việc nhắc phạm vi, test hàm chính, tài liệu luồng.
