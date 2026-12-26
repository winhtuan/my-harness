# CountingPeopleOnTrain

- Path: `D:\nodeJS_workspace\CountingPeopleOnTrain`
- Remote: `https://github.com/Halovi-Vietnam/CountingPeopleOnTrain`
- Stack: AdonisJS 5, TypeScript, PostgreSQL, Redis, Socket.io, S3
- Mục đích: trung tâm nhận số đếm, heartbeat, cảnh báo PoE/camera từ tàu

## Lệnh

- `npm run dev`
- `npm run build`
- lint/format theo package.json

## Test

Có `tests/unit/*.spec.ts` và Japa trong `.adonisrc.json`. `package.json` không có script `test`; chạy bằng `node ace test` nếu môi trường đủ.

## Liên quan

Edge: `D:\python_workspace\dem-va-hau-kiem-tren-tau`.

## Thận trọng

Cảnh báo theo episode/toa; commit gần đây hạ ngưỡng, heartbeat theo toa. Đổi ngưỡng phải xem test incident.
