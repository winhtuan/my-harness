# Durable observation memory

Discovery không còn phụ thuộc transcript gốc phải tồn tại mãi.

## Vì sao cần

Nhiều message trong SQLite trỏ tới `C:\Users\winhtuan\...`. Path đó không còn trên máy hiện tại. Nếu discovery chỉ đọc lại file, học bị mất.

## Observation lưu gì

Bảng `discovery_obs` giữ clause đã redact:

- observation_id, message_id, session_id
- source_path, project, scope
- sanitized_clause / excerpt
- normalized_clause / clause_key
- polarity, kind, fingerprint
- seen, record_index, extractor_version
- eligibility_reason, redaction_status, provenance

Không lưu raw transcript.

## Khi ingest

`learn_local` parse message, remap eligibility, rồi `backfill_observations` chỉ cho message chưa xử lý.

Message đã đọc nhưng không sinh clause vẫn được đánh dấu `discovery_processed`, để tick sau không đọc lại transcript.

Tick không đổi dữ liệu thì không đọc lại transcript.

```
python -m personal_harness observations --coverage
```

## Khi transcript mất

Full rebuild giữ observation cũ. Chỉ đọc lại file còn tồn tại để làm mới extractor.

Hạn chế: observation đã rút không thay raw transcript khi đổi extractor. Message mất nguồn và chưa từng có observation thì không bịa nội dung.

## CLI

```
python -m personal_harness observations --backfill --dry-run
python -m personal_harness observations --backfill
python -m personal_harness observations --inspect DISC-xxxxxxxx
python -m personal_harness observations --purge --yes
```

`--purge` chỉ chạy khi người dùng chủ động yêu cầu.

## Rollback

Copy `data/personal.sqlite.bak-durable` đè `data/personal.sqlite` nếu cần về schema 5. Không xóa `memory/preferences.jsonl`.
