# Bàn giao tuần 1 — pipeline học local

Ngày đo: 2026-12-25. Máy hiện tại: user `C:\Users\huuth`, repo `E:\TuanNM\harness2`.
Không đưa raw transcript, secret hay nội dung hội thoại vào tài liệu này.

## 1. Kiến trúc thực tế sau khi sửa

- `inventory.py`: quét filesystem một lần, gắn trạng thái discovered/eligible/excluded/unsupported.
- `scan.py`: nhận diện nguồn theo `PERSONAL_HARNESS_AGENT_HOME` hoặc `Path.home()`.
- `identity.py`: map repo theo root hiện tại + alias lịch sử; không gộp chỉ vì trùng tên thư mục.
- `learn.py`: discover và learn dùng chung inventory; incremental theo size/mtime/hash; retry file lỗi/partial.
- `store.py`: schema 2, migration idempotent, backup `personal.sqlite.bak-week1` trước khi nâng schema.
- `health.py`: coverage + `doctor` chỉ đọc.
- `auto.py`: tick có lock PID, log append, JSON summary, `tick_runs`.
- CLI thêm `doctor`. Scheduled Task `PersonalHarnessTick` vẫn 30 phút, gọi `shell/tick.ps1`.

Upstream `harness2/`, `docs/`, `third_party/`, `developer_knowledge/` không bị sửa trong tuần 1.

## 2. Data flow mới

Source filesystem
→ `collect_inventory()` (một lần / tick)
→ lưu `files` + meta `discover`
→ lọc conversation eligible
→ parse JSONL / JSONL.ZST
→ chuẩn hoá user text
→ dedup mirror (`independent`)
→ SQLite `messages`/`hits`/`scans`
→ checkpoint meta + `data/checkpoint.json`
→ `reports/data-coverage.md`
→ sync markdown đã duyệt (không tự promote rule)

Tick gọi discover + learn-local + report trong cùng một inventory.

## 3. Source of truth

| Bước | Nguồn đúng |
| --- | --- |
| File hội thoại hiện có | Filesystem agent home |
| Inventory lần chạy | Bảng `files` + meta `discover` / `last_discovered_at` |
| Đã đọc file nào | Bảng `scans` (`content_hash`, `status`, `scanned_at`) |
| Tin đã học | Bảng `messages` |
| Evidence độc lập | `messages.independent=1` |
| Checkpoint scan | meta `last_scan_at`, `last_successful_scan_at`, `last_ingested_at`, `latest_message_at` |
| Lịch tick | `data/tick.log` + bảng `tick_runs` |
| Rule đã duyệt | `memory/preferences.jsonl` (`status=promoted`) |
| Coverage | Inventory mới nhất, không dùng snapshot máy cũ |

## 4. Root cause từng lỗi đã xác minh

1. Coverage Cursor 12 / Grok 5: report đọc snapshot discover cũ trên user `winhtuan`, không phải scanner hiện tại. Live: Cursor 987, Grok 964.
2. Checkpoint discover/learn dừng 18/12: tick cũ không gọi discover, không cập nhật `learn-local`; CLI checkpoint không được tick ghi lại.
3. SQLite vẫn có tin tới 25/12: learn thủ công vẫn chạy được; tick chỉ skip theo size/mtime nên báo đọc 0 file.
4. `tick.log` bị ghi đè: `tick.ps1` redirect stdout kiểu overwrite. Đã đổi sang Python tự append JSON.
5. Path cũ `C:\Users\winhtuan`, `H:\Railway\harness2`: home và một số root còn cứng. Đã chuyển `Path.home()` + alias.
6. Cursor project `e-TuanNM-harness2`: lúc baseline chưa có `agent-transcripts`. Sau đó Cursor ghi transcript lồng `agent-transcripts/<session>/<session>.jsonl` khi phiên đang mở. Scanner recursive đã đọc được.
7. Grok harness2: đúng 1 session chính ngày 23/12 + 4 file subagent; tổng 23 user message. Không có session Grok trùng UUID với phiên Cursor 25/12.
8. Codex latest 18/12: đó là lịch sử DB từ máy cũ. Trên user hiện tại chỉ còn 6 file session; user message mới nhất trong file local là 2026-11-06. Phiên Codex 25/12 có lock nhưng không có JSONL export.
9. `node_repl/events.jsonl` bị nhận nhầm là hội thoại. Đã loại.
10. `_partial_tail` từng coi JSON hợp lệ thiếu newline cuối là partial, khiến 505 file bị đọc lại. Đã sửa; lần learn sau partial=0.
11. Một số session Codex lưu cả `.jsonl` và `.jsonl.zst` trong lịch sử DB. Giữ provenance, bản `.zst` thành `independent=0` khi trùng session+hash với bản thường.

## 5. File thay đổi tuần 1

Tạo mới:
- `personal_harness/inventory.py`
- `personal_harness/identity.py`
- `personal_harness/health.py`
- `tests/test_pipeline.py`
- `docs/WEEK1_HANDOFF.md`

Sửa:
- `personal_harness/scan.py`, `learn.py`, `store.py`, `extract.py`, `auto.py`, `cli.py`, `render.py`
- `config.json` (alias path cũ)
- `shell/tick.ps1`
- `README.md`
- `reports/data-coverage.md` (sau report)

Giữ nguyên thay đổi chưa commit có sẵn trước tuần 1 (`context.py`, `knowledge.py`, `reviewdiff.py`, profile/rules/projects). Không reset các file đó.

## 6. Schema và migration

Schema version 2. Migration chỉ `ADD COLUMN` / `CREATE TABLE IF NOT EXISTS`:

- `scans`: `content_hash`, `status`, `error`, `scanned_at`
- `messages`: `record_index`, `native_id`, `mirror_key`, `independent`
- `files.status`
- bảng `tick_runs(run_id, started_at, finished_at, duration_ms, status, exit_code, summary_json)`

Backup: `data/personal.sqlite.bak-week1` (tạo khi schema khác 2). Chạy lại migration không xoá lịch sử. Đã kiểm: 19085 tin trước smoke, 19086 sau tick 1 (thêm tin Cursor mới), tick 2 không tăng.

## 7. Ý nghĩa checkpoint

| Meta | Ý nghĩa |
| --- | --- |
| `last_discovered_at` | Lần inventory filesystem gần nhất |
| `last_scan_at` | Lần learn local kết thúc, kể cả không có tin mới |
| `last_successful_scan_at` | Lần scan không thất bại toàn bộ |
| `last_ingested_at` | Lần có file được parse lại |
| `latest_message_at` | `MAX(seen)` của tin đã lưu; không giả ngày |
| `last_report_at` / `last_sync_at` / `last_tick_at` | Lần report / sync / tick |

Scan thành công nhưng 0 tin mới vẫn cập nhật `last_scan_at` và `last_successful_scan_at`. `latest_message_at` giữ 2026-12-25.

Commit SQLite theo lô 25 file; file lỗi giữ `status=failed` để lần sau retry. File partial không được coi là unchanged.

## 8. Dedup strategy

Thứ tự:
1. Native id trong cùng `source_path` (`session|index|text_hash`) — exact duplicate đo được = 0.
2. Cursor/Grok cùng `session_id` + `text_hash`: giữ cả hai dòng, Grok `independent=0`.
3. Cùng agent, bản `.jsonl.zst` trùng session+hash với bản không nén: `.zst` `independent=0`.
4. Cùng `session_id` xuất hiện ở Cursor và Grok nhưng chưa đủ hash: đếm suspected, không merge.

Không dedup toàn cục theo nội dung câu. Hai session cùng câu ngắn vẫn là hai sự kiện (có test).

Số đo sau tick 2:
- exact_duplicate: 0
- cross_source / independent=0: 5359
- suspected_duplicate_sessions: 927
- unique_message (`independent=1`): 13727
- unique_session: 1525
- tổng messages: 19086

## 9. Independent evidence

Tuần 2 chỉ nên đếm `messages.independent=1`.
Mirror đã xác nhận vẫn còn trong DB để giữ provenance.
Suspected chưa merge: không tăng confidence, không xoá.

## 10. Source coverage

Đo sau tick 2 / doctor:

| Source | Discovered | Eligible | Parsed | Sessions | Messages | Latest message | Last scan | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| cursor | 987 | 987 | 987 | 945 | 5316 | 2026-12-25 | 2026-12-25T08:17:57+00:00 | healthy |
| grok | 964 | 964 | 964 | 936 | 5305 | 2026-12-25 | cùng scan | healthy |
| codex | 6 | 6 | 6 | 492 | 7362 | 2026-12-18 | cùng scan | healthy |
| claude | 1 | 1 | 1 | 76 | 1093 | 2026-12-24 | cùng scan | healthy |
| gemini | 1 | 1 | 1 | 2 | 9 | 2026-12-23 | cùng scan | healthy |
| antigravity | 1 | 1 | 1 | 2 | 9 | 2026-12-23 | cùng scan | healthy |
| copilot | 0 | 0 | 0 | 1 lịch sử | 1 | 2026-10-30 | cùng scan | source_missing |
| agents | 0 | 0 | 0 | 0 | 0 |  | cùng scan | no_new_data |
| hf-cli, claude-mem, brandhub, cursor-agents, antigravity-ide, antigravity_cockpit | 0 | 0 | 0 | 0 | 0 |  |  | source_missing |

Ghi chú nguồn:
- Cursor: transcript hợp lệ, kể cả phiên đang mở; ghi file khi phiên đã bắt đầu, không đợi kết thúc mới có file.
- Grok: mirror nhiều session Cursor (927 session trùng id). Session harness2 ngày 23/12 không có bản Cursor cùng UUID trên máy này.
- Codex: parser đọc `payload.role=user`. Latest 18/12 là lịch sử máy cũ. Live user hiện tại không có JSONL mới hơn 2026-11-06. SQLite `thread_history_1.sqlite` đọc được schema, latest user item 2026-11-06; tuần 1 không ingest SQLite này vì JSONL là export chính và history sqlite không mới hơn file local. Không đọc credential store.
- Claude: 1 file live; 76 session / 1093 tin phần lớn là lịch sử path cũ.
- Gemini/Antigravity: đọc `transcript.jsonl`. SQLite `conversations/*.db` không giải mã.
- Copilot: không có thư mục trên user hiện tại; 1 tin lịch sử giữ lại. Không coi là lỗi parser.
- Antigravity adapter: hỗ trợ transcript JSONL; SQLite hội thoại = unsupported có chủ đích.

Unmapped messages: 9674 / 19086. Trong đó project rỗng 7554 (Codex/Claude/path không có token workspace). Còn slug chưa có alias chắc: `H-Railway`, `d-dotnet-PC3`, brandhub, … Không merge theo tên thư mục.

## 11. Before / after

Baseline task 2026-12-25 (đã đối chiếu lại, không copy nguyên nếu số đã đổi):

| Metric | Trước | Sau |
| --- | --- | --- |
| Discover checkpoint | 2026-12-18 | 2026-12-25T08:17:57+00:00 |
| Learn-local checkpoint | 2026-12-18 | 2026-12-25T08:20:00+00:00 |
| Coverage Cursor / Grok | 12 / 5 | 987 / 964 |
| Tick local | đọc 0, skipped 1959 | tick2: parsed 0, unchanged 1959, inserted 0 |
| tick.log | 2 dòng bị ghi đè mỗi lần | append JSON, còn lịch sử cũ + 2 run mới |
| Schema | 1 / thiếu cột tuần 1 | 2 |
| Messages | 19085 trước smoke cuối | 19086 |
| Approved rule | 7 promoted | 7 promoted, file không đổi |
| Unmapped | chưa đo cùng định nghĩa | 9674 |
| Tick duration | không có lịch sử đủ | 113016 ms rồi 125088 ms |

Inventory live lúc audit: 3245 file / 1960 eligible. Sau loại `events.jsonl`: 3244 / 1959.

## 12. Test results

`python -m personal_harness selfcheck`: 46 tests, OK.

Bao gồm 25+ case pipeline: inventory chung, không insert trùng, append, partial tail, truncate/replace, rename, missing giữ lịch sử, parse error retry, mtime đổi nội dung giữ nguyên, alias path, không gộp repo trùng tên, mirror + câu ngắn, tick log/lock, migration idempotent, inventory cũ có cảnh báo, không lộ secret trong log, scan không tin mới, approved rule không đổi, tick hai lần.

Hạn chế test: trên Windows, case permission không chmod được như Unix; test chỉ mở file đang ghi.

Smoke thật:
- learn 1 sau sửa partial: parsed 505, partial 0, messages 19085
- learn 2: parsed 0, skipped 1959, inserted 0, messages 19085
- tick 1: modified 1, messages 19085→19086, exit 0
- tick 2: unchanged 1959, inserted 0, messages giữ 19086, exit 0

## 13. Lệnh CLI đã kiểm chứng

PowerShell, cwd `E:\TuanNM\harness2\personal-harness`, `PYTHONPATH` trỏ cùng thư mục:

```
python -m personal_harness selfcheck
python -m personal_harness learn --source local
python -m personal_harness tick
python -m personal_harness report
python -m personal_harness doctor
schtasks /query /tn PersonalHarnessTick /fo LIST
```

`doctor` chỉ đọc. Task `PersonalHarnessTick` trạng thái Ready, lặp 30 phút, chạy `shell\tick.ps1`. Backup task: `data/tick-task-backup.xml`.

## 14. Known limitations

- 9674 tin chưa map repo; Codex/Claude thường không có token `projects/<slug>`.
- 8690 tin lịch sử chưa có `native_id` vì file nguồn đã biến mất, không reparse được.
- 927 session Cursor/Grok trùng id: phần lớn đã hạ independent theo hash; phần hash lệch vẫn suspected.
- Codex không còn ghi JSONL cho mọi phiên mới; tuần 1 chưa ingest sqlite history.
- Antigravity SQLite không đọc.
- WSL path không xuất hiện trên máy này.
- `tick.ps1` vẫn trỏ Python 3.13 của user hiện tại.
- `messages_inserted` trên hai tick smoke là số tin trong file parse lại (tick 1 ghi 3); DB thực tăng 1. Sau smoke đã đổi sang hiệu số COUNT trước/sau; chưa chạy lại tick thật sau đổi đó.
- Learn unchanged vẫn hash khi mtime đổi; một vòng ~2 phút trên ~1960 file.
- Không sửa regex LP-* / scoring / L1-L3.

## 15. Chưa giải quyết

- Adapter Codex sqlite nếu JSONL tiếp tục không được ghi.
- Map nốt workspace slug còn lại khi có bằng chứng path, không đoán theo tên.
- Backfill `native_id` cho tin lịch sử nếu tìm lại được file.
- Import thủ công export Codex/Claude nếu user cung cấp file hợp lệ.
- Concurrent tick trên dữ liệu thật: đã test fixture; smoke thật chạy tuần tự hai lần.

## 16. API tuần 2 nên dùng lại

- `collect_inventory()`, `conversation_files()`, `save_inventory()`
- `learn_local()`, `mark_mirrors()`, `remap_projects()`
- `canonical_project()`, `unmapped_project()`
- `coverage_rows()`, `doctor_text()`, `duplicate_summary()`
- `Store.scan_row()`, `mark_scanned()`, `rename_source()`
- meta checkpoint ở mục 7
- `messages.independent`, `mirror_key`, `tick_runs`

Đừng dùng `reports/data-coverage.md` cũ làm inventory.

## 17. Thứ tự tuần 2 đề xuất

1. Dùng `independent=1` làm evidence; xử lý suspected còn lại nếu đủ hash/session.
2. Giảm unmapped: cwd Codex/Claude + alias có bằng chứng.
3. Nếu Codex tiếp tục không xuất JSONL: adapter sqlite read-only, không đụng credential.
4. Incremental context rendering.
5. LP-* / scoring / conflict — sau khi evidence sạch.
6. Developer knowledge, GitNexus, Harness² Windows/WSL2 để sau.

## 18. Rollback

1. Dừng task nếu đang chạy: `schtasks /end /tn PersonalHarnessTick` (không bắt buộc admin nếu task của chính user).
2. Khôi phục DB: copy `data/personal.sqlite.bak-week1` đè `data/personal.sqlite` khi không còn process giữ file.
3. Khôi phục task: `schtasks /create /tn PersonalHarnessTick /xml data/tick-task-backup.xml /f`
4. Code: hoàn tác các file mục 5; không `git reset --hard` vì còn thay đổi chưa commit từ trước tuần 1.
5. Không xoá `data/` nếu cần giữ lịch sử tick/log.
