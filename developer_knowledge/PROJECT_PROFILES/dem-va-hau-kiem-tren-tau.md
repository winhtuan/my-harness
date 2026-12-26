# dem-va-hau-kiem-tren-tau

- Path: `D:\python_workspace\dem-va-hau-kiem-tren-tau`
- Stack: Python, YOLO, tracker, SQLite, RTSP
- Mục đích: đếm khách lên/xuống trên tàu, hậu kiểm video, sync trung tâm

## Tài liệu

`docs/kien-truc-nghiep-vu.md` — nghiệp vụ 2 vạch, config `configs/two-line.yaml`.

## Chạy

`python -m src.app.main --config configs/two-line.yaml`

## Cấu trúc

`src/video`, `src/preprocess`, `src/tracking`, `src/events`, `configs/`, `tests/`.

## Test

Có 14 file pytest trong `tests/` (counting, tracking, detection, heartbeat, upload). Chưa chạy trong khảo sát này.

## Thận trọng

Không stream camera live lên server. Đổi vạch/ROI phải đối chiếu config vận hành, không sửa YAML production tùy tiện.
