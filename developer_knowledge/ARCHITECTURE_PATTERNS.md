# Pattern kiến trúc

## RailwayPatrol

Laravel 5.7 monolith + Blade + JS bản đồ + Redis + Elasticsearch + WebSocket (beyondcode/laravel-websockets).

Luồng điển hình:

`routes` → `Back\*Controller` hoặc `ApiRequest\*Controller` → `Services` → `Repositories` → Model/Redis/ES.

- Setting theo công ty: `SettingRepository` + `CacheSettingService` (Redis hash `settings`).
- Cảnh báo tuần đường: `PatrolAlertService` giữ state Redis, phát `PatrolAlertChanged`.
- GPS/bản đồ: `Map`, `PatrolMapCacheService`, `public/js/patrol-map.js`, `MapController`.
- Job định kỳ: `app/Console/Commands`, schedule mỗi phút trong `Kernel.php`. Không có `app/Jobs`.
- Mobile/đầu máy/gác chắn gọi API trong `ApiRequest`.

Phụ thuộc runtime: MySQL/Postgres tùy môi trường, Redis, Elasticsearch. Không đọc `.env` khi khảo sát.

Vùng thận trọng: `ApiRequestcontroller` (sendLocations), `MapController`, `patrol-map.js`, `config/app.php`, setting theo công ty.

## Hệ tuần đường liên repo

```
tuan-duong-android  --API/WS-->  RailwayPatrol  --WS/API-->  patrol_speaker
```

Đổi payload API phải đối chiếu `RailwayPatrol/docs`.

## adonis-hrm + hrm-fe-v2

- BE Adonis 6: controller, repository, validator, service, jobs/seeder khi boot.
- FE Ant Design Pro gọi `/api/v1/...`.
- Quyền: 403 không đồng nghĩa logout; session yêu cầu chỉ logout khi `ACCOUNT_LOCKED`.

## CountingPeopleOnTrain + dem-va-hau-kiem-tren-tau

- Edge Python: YOLO + tracker + 2 vạch, SQLite local, sync S3/API.
- Trung tâm AdonisJS nhận counter, heartbeat, cảnh báo PoE.
- Camera không stream live lên server.

## Pattern dùng lại

- Repository cho truy cập dữ liệu (Laravel và Adonis).
- Service cho nghiệp vụ cảnh báo/lương.
- Cache Redis cho setting đọc nhiều.
- Feature flag theo công ty, mặc định tắt với tính năng loa/icon mới.

## Không áp toàn cục

- Static service Laravel không phải chuẩn HRM.
- Clean architecture đầy đủ không thấy trên các repo này.
