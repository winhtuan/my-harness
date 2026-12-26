# Hướng dẫn kiểm thử

Không suy diễn thành quy chuẩn nếu repo không có bằng chứng.

## RailwayPatrol

- Có PHPUnit 7, 22 file `tests/Unit/*Test.php`. Confirmed.
- Test CRUD có thể phụ thuộc DB local. Train proximity, locomotive, ES gần như chưa có test.
- Có `tests/js/patrol-map-flags.test.js` dùng `node:test`. Confirmed ở PR #39.
- `phpunit.xml` khai báo suite Feature nhưng không thấy `tests/Feature`. Confirmed thiếu.
- Test mới dùng Redis giả (`Redis::swap`), Event fake, assert copy cảnh báo.
- Test cũ `MapSeviceTest` còn comment, assertion bị vô hiệu. Đây là legacy, không phải mẫu mới.
- Lệnh: `vendor/bin/phpunit` hoặc `php vendor/phpunit/phpunit/phpunit`.
- JS: `node --test tests/js/patrol-map-flags.test.js`.
- Session yêu cầu test chặt `sendLocations`. Có `SendLocationsLogicTest`.

## adonis-hrm

- `node ace test`, suite unit + integration. Confirmed nhiều file `*.spec.ts`.
- Đổi công thức lương thì cập nhật unit test. Confirmed trên commit 2026-12.

## hrm-fe-v2

- Có script `jest`/`npm test`. Chỉ thấy 3 file test util/config. Phủ UI thấp. Confirmed.

## CountingPeopleOnTrain

- Có `tests/unit/*.spec.ts` cho incident/heartbeat/PoE. Confirmed.
- `package.json` không có script `test`. Japa có trong `.adonisrc.json`.

## dem-va-hau-kiem-tren-tau

- Có 14 file pytest trong `tests/`. Confirmed; chưa chạy trong khảo sát này.

## patrol_speaker

- Không thấy test tự động. Kiểm tra thực tế: chạy app, xem log WS/TTS. Confirmed thiếu unit test.

## tuan-duong-android

- Có 4 file unit test Robolectric trong `app/src/test`. `RequestManagerTest` đang `@Ignore`. Phủ mỏng. Vẫn cần build APK, cài máy, gọi API.

## Chiến lược khi sửa

1. Chạy test sẵn có của module vừa sửa.
2. Thêm test nếu repo đã có kiểu test đó (PHPUnit/Adonis/node:test).
3. Với speaker/Android: ghi rõ đã kiểm tra tay những bước nào.
4. UI web: mở trình duyệt, đi hết luồng vừa sửa.
5. Không báo xong nếu test chưa chạy được; nêu lý do.

## Edge case đã thấy trong session

- GPS gửi batch, phải xét từng điểm theo ca.
- TTL tín hiệu tuần đường vs ngủ quên.
- Setting theo công ty, không dùng chung `.env`.
- 403 vs khóa tài khoản trên HRM.
