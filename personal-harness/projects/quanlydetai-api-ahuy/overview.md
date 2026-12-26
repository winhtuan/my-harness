# quanlydetai-api-ahuy

Nguồn: `D:\frontend_workspace\ahuy_quanlydetai\quanlydetai-api` (Git repo riêng). Không dùng convention của repo khác.

## Hệ thống

- Backend AdonisJS 6 (`@adonisjs/core` ^6.18, TypeScript ~5.8, ESM)
- ORM & DB: Lucid ORM (`@adonisjs/lucid`), PostgreSQL (`pg`)
- Queue & Cache: Redis + BullMQ (`ioredis`, `bullmq`)
- Validate & Auth: VineJS (`@vinejs/vine`), `@adonisjs/auth`
- Tiện ích: Nodemailer, ExcelJS, XLSX, Docxtemplater + PizZip

## Cấu trúc & luồng chính

- Routes: `start/routes.ts`
- Kernel: `start/kernel.ts`
  - Named middleware: `auth`, `role`, `permission`, `personalWorkspace`
  - Router middleware: `backup_lock_middleware`, `audit_log_middleware`
- Controllers: `app/controllers/` và `app/controllers/admin/` (Auth/IAM/Roles/Permissions, Profiles/Staffs/Students, Publications, Ideas & Council Sessions, Call for Proposals & Registrations, Project Proposals/Outlines/Reviews/Defenses/Budgets/Approvals/Contracts/Module56, KPIs, Catalogs, Notifications, Public Projects, Backups)
- Các thư mục code khác: `app/models/`, `app/services/`, `app/validators/`, `app/queues/`, `app/utils/`
- Import alias: `#controllers/*`, `#models/*`, `#services/*`, `#validators/*`, `#middleware/*`, `#utils/*`, `#queues/*`
- Database: `database/migrations/`, `database/seeders/`, `database/seed_data/`
- File tĩnh/upload: `/storage/profile-attachments/:filename`, `/storage/contract-templates/:filename`

## Lệnh thường dùng

- `npm run dev` (`node ace serve --hmr`)
- `npm run build` (`node ace build`)
- `npm run typecheck` (`tsc --noEmit`)
- `npm run lint`
- `npm run test` (`node ace test`)
- `npm run worker:cfp-email`

## Nghiệp vụ Kết quả NCKH (`/api/admin/publications`)

- Chi tiết đầy đủ: `projects/quanlydetai-frontend-ahuy/research-outputs-business.md`
- Quyền: `publication.view/create/update/delete/review/approve`. Quy đổi giờ/điểm QĐ 1883 tại `app/services/kpi_engine/publication_strategy.ts` (mục 1–5 chia n/p, mục 6+ chia `% đóng góp`; `MULTIPLY_A` `a ∈ {2, 1.5, 1}`, `MULTIPLY_C` xếp loại nghiệm thu, `HDGSNN_POINTS_TO_HOURS` = `score × 600`, nữ `× 1.2`, `MIXED` `× 0.5`; loại bỏ profile admin khỏi `publication_authors`).
- Vòng đời `reviewStatus`: `NEW` → `CORRECTION_REQUESTED` → `CORRECTED` → `APPROVED`.
- **5 điểm chờ trao đổi người hướng dẫn (giữ nguyên hành vi hiện tại, không tự ý đổi):**
  1. `kpi_engine_service.ts` và `nckh_data_report_service.ts` chưa lọc `review_status = 'APPROVED'`.
  2. `publications_controller.ts` chưa khóa NCV sửa/xóa bài `APPROVED`.
  3. Bài Admin tạo (`profile_id = null`) không bắn thông báo khi `request-correction` và NCV không sửa được.
  4. FE `handleSave` chặn đủ trường duyệt dù Alert nói lưu nháp; BE `POST /approve` chưa kiểm tra lại QĐ 1883.
  5. Bảng `publications` chưa lưu `approved_by`/`approved_at` và xóa `correction_reason = null` khi `CORRECTED`/`APPROVED`.

## Thận trọng

- Không đọc/chép `.env` hay đưa secret/mật khẩu vào chat hoặc context
