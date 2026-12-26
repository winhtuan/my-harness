# harness2

Repo này gồm ba phần. Không dùng convention của repo khác.

## Thành phần

- `harness2/`, `docs/`, `third_party/`: framework Harness² upstream, Apache 2.0. Không sửa khi chưa được yêu cầu.
- `personal-harness/`: học từ lịch sử local, SQLite, không gọi model. Candidate chỉ thành rule khi người dùng approve.
- `developer_knowledge/`: tài liệu phân tích. Chỉ tham chiếu, không tự biến thành rule.

## Pipeline

Inventory → parse JSONL → SQLite `personal-harness/data/personal.sqlite` → mapping repo → evidence độc lập → candidate → context.

Checkpoint nằm trong meta SQLite và `personal-harness/data/checkpoint.json`.

## Lệnh đã kiểm chứng

Chạy trong `personal-harness`:

```
python -m personal_harness doctor
python -m personal_harness status
python -m personal_harness tick
python -m personal_harness learn --source local
python -m personal_harness review-candidates
python -m personal_harness report
python -m personal_harness sync --dry-run
python -m personal_harness selfcheck
python -m personal_harness trace --marker <marker>
```

Windows Scheduled Task: `PersonalHarnessTick`, 30 phút.

## Ranh giới

- Không sửa upstream, `third_party`, hay hàng loạt `developer_knowledge`.
- Không đưa transcript thô hoặc secret vào context.
- Rule hành vi chỉ lấy từ preference đã approve.
