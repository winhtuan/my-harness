# RailwayPatrol

- Path: `D:\php_workspace\RailwayPatrol`
- Remote: `https://github.com/Halovi-Vietnam/RailwayPatrol`
- Stack: PHP 7.1+, Laravel 5.7, Blade, Redis/Predis, Elasticsearch 7, laravel-websockets, MySQL-style Eloquent
- Mục đích: giám sát tuần đường, gác chắn, đầu máy, cảnh báo loa

## Cấu trúc

- `app/Http/Controllers/Back` web admin
- `app/Http/Controllers/ApiRequest` API mobile
- `app/Http/Controllers/CrossingGuard` map kiosk gác chắn
- `app/Services`, `app/Repositories`, `app/Models`
- `app/Console/Commands` cron cảnh báo; `Kernel.php` chạy longstop/deviation/sync mỗi phút
- Không có `app/Jobs`
- `public/js/patrol-map.js`, `resources/views/maps`
- `docs/` API Android và bàn giao
- `tests/Unit`, `tests/js`

## Lệnh

- Cài: `composer install`
- Front: `npm run dev` / `npm run prod` (Laravel Mix 4). `public/js/patrol-map.js` đứng riêng, không qua Mix
- Test PHP: `vendor/bin/phpunit`
- Test JS: `node --test tests/js/patrol-map-flags.test.js` (không có script trong `package.json`)
- Cron: `php artisan schedule:run`
- WS: laravel-websockets, docs ghi port `6001` (không đọc `.env`)
- `readme.md` vẫn là mẫu Laravel, không phải hướng dẫn dự án

## Convention riêng

- Setting theo `company_id`, cache Redis
- Feature loa/icon mặc định tắt
- Locale mặc định `vn`
- Comment nghiệp vụ mới bằng tiếng Việt; boilerplate Laravel còn tiếng Anh
- Controller API cũ còn lớn; code mới tách Service
- GPS: `PatrolLocationRepository::normalizeLocations` dedupe theo `time`, sort tăng dần
- API mobile hay trả chuỗi `success`/`fail`
- Màu cảnh báo bản đồ hardcode `#e53935` / `#dd4b39`; cờ icon theo công ty, không có theme màu trong DB

## Thận trọng

- `ApiRequestcontroller::sendLocations` là hàm chính
- Không hardcode company id
- Đổi GPS/map phải xem JS + MapController + ES
- Giữ nguyên văn câu loa nếu không được yêu cầu đổi
- Cột `longtitude` là tên cũ, không tự đổi
- Production cần Redis và `schedule:run`

## Test thực tế

22 file `tests/Unit`. Alert/setting có Redis fake. CRUD test có thể đụng DB local. Không có thư mục Feature. Train proximity / locomotive / ES gần như chưa có test.
