# adonis-hrm

- Path: `D:\nodeJS_workspace\adonis-hrm`
- Remote: `https://github.com/Halovi-Vietnam/adonis-hrm`
- Stack: AdonisJS 6, TypeScript, Lucid, Vine
- Mục đích: HRM xí nghiệp đầu máy — nhân sự, chấm công, lương, nghỉ phép

## Cấu trúc

- `app/controllers/*_controller.ts`
- `app/repositories/*_repository.ts`
- `app/validators`, `app/services`, `app/models`
- `tests/unit`, `tests/integration`

## Lệnh

- `npm run dev` / `node ace serve --watch`
- `npm test` / `node ace test`
- `npm run lint`, `npm run typecheck`

## Convention

- Tên file snake_case tiếng Việt không dấu
- Controller gọi repository, validate trước
- Commit gần đây của Thien, message tiếng Việt, thường kèm test khi đổi lương

## Thận trọng

- Query raw dễ lệch số binding (session production)
- Import Excel lương: kiểm tra dữ liệu bắt buộc trước khi xuất
- Không đổi workflow duyệt nếu yêu cầu không nêu
