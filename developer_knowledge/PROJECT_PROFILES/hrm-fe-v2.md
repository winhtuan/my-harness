# hrm-fe-v2

- Path: `D:\frontend_workspace\hrm-fe-v2`
- Remote: `https://github.com/Halovi-Vietnam/hrm-fe-v2`
- Stack: React, Ant Design Pro, Umi Max
- Mục đích: giao diện HRM, gọi API `adonis-hrm`

## Cấu trúc

`src/pages/<nghiep-vu>/` với list/create/edit, components, hooks, columns.

## Lệnh

- `npm run start:dev`
- `npm run build`
- `npm test` / `jest`
- `npm run lint`

## Test

Chỉ thấy 3 file Jest: `tinhSoNgayNghi.test.ts`, `date.test.ts`, `config.prod.test.ts`. Phủ UI thấp.

## Convention

- Bám đúng view người dùng chỉ. Session: sửa nhầm header thì revert; không xóa view upload khi chỉ sửa view tính lương.
- Phân quyền ẩn/hiện nút theo key quyền.
- 403: không logout trừ `ACCOUNT_LOCKED`.

## Thận trọng

- Path API phải khớp `start/routes.ts` của BE (`/api/v1/...`)
- Sửa UI phải kiểm tra trên trình duyệt
- Mock Ant Design Pro không thay API thật khi `MOCK=none`
