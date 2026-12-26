# Review GitHub

Tác giả PR: winhtuan. Người review được lọc: lehuuthien2. Resolved không có nghĩa là mọi đề xuất đã được làm.

| PR | Trạng thái | Merge | Quyết định review | Tiêu đề |
| --- | --- | --- | --- | --- |
| [#31](https://github.com/Halovi-Vietnam/RailwayPatrol/pull/31) | MERGED | 2026-12-12T03:17:07Z | CHANGES_REQUESTED | Feat/violation audio alert |
| [#37](https://github.com/Halovi-Vietnam/RailwayPatrol/pull/37) | CLOSED |  |  | Feat/violation audio alert |
| [#38](https://github.com/Halovi-Vietnam/RailwayPatrol/pull/38) | CLOSED |  |  | feat(alerts): chuyển cờ bật/tắt loa trạm và icon vi phạm theo công ty sang DB/Redis, thêm popup xác nhận GD |
| [#39](https://github.com/Halovi-Vietnam/RailwayPatrol/pull/39) | MERGED | 2026-12-16T02:56:55Z |  | Chuyển cờ bật/tắt loa trạm và icon vi phạm theo công ty sang DB/Redis, thêm popup xác nhận  |
| [#40](https://github.com/Halovi-Vietnam/RailwayPatrol/pull/40) | MERGED | 2026-12-16T04:47:10Z |  | feat: cập nhật tên và logo (#32) |
| [#41](https://github.com/Halovi-Vietnam/RailwayPatrol/pull/41) | MERGED | 2026-12-16T04:50:25Z | APPROVED | refactor(alerts): xóa popup xác nhận cảnh báo GD |
| [#42](https://github.com/Halovi-Vietnam/RailwayPatrol/pull/42) | MERGED | 2026-12-17T03:44:05Z |  | feat: nâng ngưỡng kiểm tra vi phạm tốc độ lên 5 |
| [#43](https://github.com/Halovi-Vietnam/RailwayPatrol/pull/43) | MERGED | 2026-12-18T06:35:01Z | CHANGES_REQUESTED | feat: tô màu lượt đi và lượt về trên bản đồ tuần đường |
| [#44](https://github.com/Halovi-Vietnam/RailwayPatrol/pull/44) | MERGED | 2026-12-23T08:50:41Z |  | fix: giữ bộ đếm quay đầu khi GPS xen điểm không hợp lệ |
| [#45](https://github.com/Halovi-Vietnam/RailwayPatrol/pull/45) | MERGED | 2026-12-23T09:50:14Z |  | fix: tô xanh đoạn chưa xác định được chiều trên bản đồ |
| [#46](https://github.com/Halovi-Vietnam/RailwayPatrol/pull/46) | MERGED | 2026-12-24T04:22:08Z |  | style: đổi màu lượt về sang xanh lá |

Số nhận xét đã lưu: 10.

## PR #31 · inline · .env.example

- URL: https://github.com/Halovi-Vietnam/RailwayPatrol/pull/31#discussion_r4869278605
- Ngày: 2026-12-10 · resolved=1 · outdated=1 · commit=134feb589c98b3d04a26ddaa36c943f088c8997d
- Nhóm từ khóa: khac

mấy cái cài đặt này theo công ty, k phải áp dụng chung

## PR #31 · inline · app/Services/PatrolAlertService.php

- URL: https://github.com/Halovi-Vietnam/RailwayPatrol/pull/31#discussion_r4869291266
- Ngày: 2026-12-10 · resolved=0 · outdated=1 · commit=134feb589c98b3d04a26ddaa36c943f088c8997d
- Nhóm từ khóa: khac

tại sao cần cooldown ? hỏi a Huy rồi à
nếu cần thì phải đưa vào db (setting) cho từng công ty, config chỉ là khởi tạo ban đầu chứ k phải cứng như vậy

## PR #31 · inline · config/app.php

- URL: https://github.com/Halovi-Vietnam/RailwayPatrol/pull/31#discussion_r4869301600
- Ngày: 2026-12-10 · resolved=0 · outdated=1 · commit=134feb589c98b3d04a26ddaa36c943f088c8997d
- Nhóm từ khóa: khac

3 loại này sẽ dc cài đặt theo từng công ty, họ sẽ chọn phát âm loại nào chứ k phải luôn phát 3 thằng này

## PR #31 · inline · app/Console/Commands/CheckDeviationCommand.php

- URL: https://github.com/Halovi-Vietnam/RailwayPatrol/pull/31#discussion_r4883974151
- Ngày: 2026-12-11 · resolved=1 · outdated=1 · commit=8ca7d507f7223e6fc5cc2c216e71fb8e0550f3f1
- Nhóm từ khóa: khac

nên làm đúng convension của ngôn ngữ

## PR #31 · inline · app/Http/Controllers/Back/SettingController.php

- URL: https://github.com/Halovi-Vietnam/RailwayPatrol/pull/31#discussion_r4883980461
- Ngày: 2026-12-11 · resolved=1 · outdated=1 · commit=8ca7d507f7223e6fc5cc2c216e71fb8e0550f3f1
- Nhóm từ khóa: khac

kiểm tra lại convension

## PR #31 · inline · app/Http/Controllers/ApiRequest/ApiRequestcontroller.php

- URL: https://github.com/Halovi-Vietnam/RailwayPatrol/pull/31#discussion_r4884177672
- Ngày: 2026-12-11 · resolved=1 · outdated=1 · commit=74846e99cff1da3d4f6e429c314ef52f563f230d
- Nhóm từ khóa: khac

e k nhìn thấy code đang dùng snake_case à, chỉ cần nhìn lên 1 chút là thấy mà ?

## PR #42 · issue · không gắn file

- URL: https://github.com/Halovi-Vietnam/RailwayPatrol/pull/42#issuecomment-7764247360
- Ngày: 2026-12-16 · resolved=0 · outdated=0 · commit=không có
- Nhóm từ khóa: khac

e hỏi những thông tin ghi trong issue chưa ?

## PR #43 · issue · không gắn file

- URL: https://github.com/Halovi-Vietnam/RailwayPatrol/pull/43#issuecomment-7801911268
- Ngày: 2026-12-17 · resolved=0 · outdated=0 · commit=không có
- Nhóm từ khóa: khac

mỗi lần gọi api thì e đều tính lại 1 lần tất cả vị trí à, tốn tài nguyên lắm
e tìm cách tối ưu xem

## PR #43 · review-CHANGES_REQUESTED · không gắn file

- URL: https://github.com/Halovi-Vietnam/RailwayPatrol/pull/43#pullrequestreview-6404388406
- Ngày: 2026-12-18 · resolved=0 · outdated=0 · commit=không có
- Nhóm từ khóa: khac

mỗi lần gọi api đều quét tất cả dữ liệu gps, tốn tài nguyên, cần tối ưu

## PR #43 · review-CHANGES_REQUESTED · không gắn file

- URL: https://github.com/Halovi-Vietnam/RailwayPatrol/pull/43#pullrequestreview-6404498363
- Ngày: 2026-12-18 · resolved=0 · outdated=0 · commit=không có
- Nhóm từ khóa: khac

phía sv vẫn trả full, client vẫn vẽ full chứ k vẽ nối, cần tối ưu hoặc nói điểm khó khi làm
