# Quy chuẩn viết code

Chỉ ghi convention có bằng chứng. Convention riêng repo nằm ở `PROJECT_PROFILES/`.

## Global (nhiều repo Halovi gần đây)

| Mục | Quy ước | Mức |
| --- | --- | --- |
| Ngôn ngữ comment | Tiếng Việt, câu ngắn | Confirmed |
| Commit message | Tiếng Việt hoặc Anh; PR RailwayPatrol gần đây tiếng Việt, có prefix `feat`/`refactor` | Confirmed |
| Tái sử dụng | Gọi service/repository sẵn có | Confirmed |
| Config nghiệp vụ | Không hardcode nếu đã có setting/config | Confirmed |
| Diff | Chỉ file trong yêu cầu | Confirmed từ session |

## RailwayPatrol (Laravel 5.7)

- Class: PascalCase. Một số tên cũ lệch: `ApiRequestcontroller`, test `MapSeviceTest`.
- Method: camelCase. Hằng số UPPER trong service/controller.
- File PHP theo PSR-4 `App\`.
- Service: `app/Services/*Service.php`, nhiều method `public static`.
- Repository: `app/Repositories/*Repository.php`, lẫn method static và instance.
- Cột DB/API cũ dùng `longtitude` (không phải `longitude`).
- Request: `app/Http/Requests/*Request.php`.
- Lang: `resources/lang/vn` và `en`.
- Comment PHPDoc + dòng `//` tiếng Việt ở nhánh nghiệp vụ.
- Log: `Log::warning/error/info`, kèm device_code hoặc company_id.
- Lỗi setting: bắt `\Throwable`, log, trả mặc định an toàn (loa tắt).

## adonis-hrm

- File: snake_case tiếng Việt không dấu: `nghi_pheps_controller.ts`, `luong_lm_repository.ts`.
- Class controller: PascalCase + `Controller`.
- Import nội bộ qua `#controllers/*`, `#repositories/*`.
- Validate bằng Vine/validator trước khi gọi repository.
- Message API tiếng Việt: `Thêm thành công`.

## hrm-fe-v2

- Ant Design Pro / Umi. Trang theo domain tiếng Việt không dấu: `src/pages/nghi-phep`, `thong-tin-nhan-su`.
- Tách `index/create/edit`, `components/`, `hooks/`, `columns/`.

## patrol_speaker

- Một file chính `patrol_speaker.py`. Hằng số từ `.env`.
- Docstring module mô tả chế độ tuần đường / gác chắn.
- Log file xoay vòng; session yêu cầu không để log phình vô hạn.

## tuan-duong-android

- App nội bộ, cài APK trực tiếp, không lên CH Play. Session yêu cầu ghi chú điều này.
- Tài liệu API nằm ở repo RailwayPatrol `docs/android-*.md`.

## Không làm

- Không đổi tên class legacy chỉ để “đẹp” nếu yêu cầu không đụng tới.
- Không copy convention Adonis snake_case sang Laravel.
- Không coi candidate trong `personal-harness` là chuẩn đã chốt.
