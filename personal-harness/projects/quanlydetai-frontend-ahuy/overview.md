# quanlydetai-frontend-ahuy

Nguồn: `D:\frontend_workspace\ahuy_quanlydetai\quanlydetai-frontend` (Git repo riêng). Không dùng convention của repo khác.

## Hệ thống

- Frontend Umi Max (`@umijs/max` ^4.6.5), React + TypeScript 5
- UI & biểu đồ: Ant Design (`antd` ^5.4), ProComponents (`@ant-design/pro-components`), Ant Design Plots (`@ant-design/plots`)
- Locale mặc định: `vi-VN`
- Layout title: `KHCN & ĐMST`

## Cấu hình & Proxy

- `.umirc.ts`: bật `hash: true`; proxy `/api`, `/storage`, `/uploads` sang `http://localhost:3333`

## Cấu trúc chính

- Runtime & Layout/Menu: `src/app.tsx` (lọc menu theo quyền `PERM` / `hasAnyPermission`, dựng menu con `/research-outputs`, header `NotificationBell`, `AdminSettingsGear`)
- Phân quyền: `src/access.ts`, `src/utils/permission.ts`, `src/utils/adminKeKhai.ts`
- Pages (`src/pages/`): `login`, `user`, `public`, `Home`, `profile`, `my-personal-profile`, `ideas`, `projects`, `research-outputs`, `finance`, `reports`, `users`, `admin`, `Access`
- Thư mục khác: `src/services/`, `src/models/`, `src/types/`, `src/utils/`, `src/components/`, `specs/`

## Lệnh thường dùng

- `npm run dev` (`max dev`)
- `npm run build` (`max build`)
- `npm run format`

## Nghiệp vụ Kết quả NCKH (`/research-outputs`)

- Chi tiết đầy đủ: `projects/quanlydetai-frontend-ahuy/research-outputs-business.md`
- Màn quản trị toàn trường (`publication.view/create/update/delete/review/approve`), tách biệt `/profile/me`.
- Lọc mặc định theo **Năm tài chính (`01/04 → 31/03`)** và cây danh mục 3 cấp QĐ 1883 (11 nhóm `QD_R<n>`: mục 1–5 chia n/p, mục 6+ chia `% đóng góp` tổng 100%).
- Vòng đời `reviewStatus`: `NEW` → `CORRECTION_REQUESTED` → `CORRECTED` → `APPROVED`.
- **5 điểm chờ trao đổi người hướng dẫn (giữ nguyên hành vi hiện tại, không tự ý đổi):**
  1. KPI & báo cáo hiện tính mọi `reviewStatus`, không lọc `APPROVED`.
  2. NCV vẫn sửa/xóa được bài `APPROVED` và giữ nguyên trạng thái.
  3. Bài Admin tạo mới (`profile_id = null`) không gửi thông báo khi yêu cầu hiệu chỉnh và NCV không sửa được ở `/profile/me`.
  4. Alert nói cho lưu nháp nhưng FE `handleSave` đang chặn theo `kiemTraDayDuDeDuyet`; BE `/approve` không kiểm tra lại QĐ 1883.
  5. Chưa lưu vết `approved_by`/`approved_at` và lịch sử `correction_reason` (bị xóa `null` khi `CORRECTED`/`APPROVED`).

## Thận trọng

- Không đọc/chép `.env` hay đưa secret vào chat hoặc context
- Sửa giao diện web phải kiểm tra luồng trên trình duyệt trước khi báo xong
