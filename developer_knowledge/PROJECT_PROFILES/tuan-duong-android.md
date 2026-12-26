# tuan-duong-android

- Path: `E:\android_workspace\tuan-duong-android`
- Remote: `https://github.com/Halovi-Vietnam/tuan-duong-android`
- Stack: Android Java, compileSdk 29, flavor `regular`/`google`/`hidden`/`locomotive`, Retrofit, Firebase
- Mục đích: app tuần đường / đầu máy gửi vị trí, nhận cảnh báo

## Tài liệu

- `docs/tuanduong-android-ban-giao-ky-thuat.html`
- `docs/co-che-gui-vi-tri-gps.md`
- API phía server: `D:\php_workspace\RailwayPatrol\docs\android-*.md`

## Convention / vận hành

- Cài APK trực tiếp, không đưa lên CH Play. Session yêu cầu ghi chú điều này.
- Service tracking chạy nền; session từng yêu cầu nút chạy hoạt động như restart.
- GitNexus đã index repo này.

## Test

Có 4 file `app/src/test`: `LocationMovementHelperTest`, `ProtocolFormatterTest`, `DatabaseHelperTest`, `RequestManagerTest` (`@Ignore`). Phủ mỏng, chưa thấy instrumented test. Vẫn cần build APK và cài máy.

## Thận trọng

- `google-services.json` là cấu hình Firebase, không đưa vào knowledge base
- Đổi ack/alert phải khớp API RailwayPatrol
- `app/build` thuộc gitignore Android
