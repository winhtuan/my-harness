# Bàn giao tuần 2 — chất lượng dữ liệu, học cá nhân và context

Ngày đo: 2026-12-25. Không đưa raw transcript, secret hay nội dung hội thoại vào tài liệu này.

## 1. Kiến trúc cuối cùng

Giữ pipeline tuần 1. Bổ sung lớp mapping/evidence, extraction chặt hơn, context L1/L2/L3.

- `inventory.py`, `scan.py`, `learn.py`: discover/learn/tick như tuần 1.
- `identity.py`: map repo theo cwd, root/alias, slug workspace, parent session. Version `map-2`.
- `evidence.py`: gắn `mapping_*` và `evidence_scope`. Dry-run, snapshot, rollback.
- `extract.py`: `noise-4`, `extract-2`. Lọc prompt copy, quote, code, câu hỏi, one-time.
- `render.py`: candidate theo independent evidence; conflict không tự chọn bên.
- `context.py`: L1 rule đã approve, L2 overview repo, L3 chỉ tham chiếu file còn tồn tại.
- `auto.py`: tick render sau sync; metric context; `resolve_python()`.
- Schema SQLite: 3. Backup tuần 2: `data/personal.sqlite.bak-week2`. Backup tuần 1 giữ nguyên.

Upstream `harness2/`, `docs/`, `third_party/` không sửa. `developer_knowledge/` chỉ đọc/tham chiếu.

## 2. Data flow

Filesystem → inventory → parse JSONL → `messages`/`hits` → `mark_mirrors()` → `remap` mapping/evidence → candidate từ tin `independent=1` và scope `global|project` → review thủ công → L1/L2/L3.

Tick: lock → inventory → learn local → report → sync nếu có file parse lại → render context theo hash.

## 3. Repository identity model

Thứ tự bằng chứng:

1. cwd nằm trong root/alias đã cấu hình
2. slug workspace khớp đúng một root/alias
3. parent session đã verified, chỉ khi path có `subagents`
4. cwd Codex thuộc `Documents\Codex` hoặc `.codex\.chatgpt-projects` → `not_applicable`
5. scratch workspace → `not_applicable`

Không map theo tên folder trùng, từ khóa trong câu, hay repo dùng nhiều nhất.

Trạng thái: `verified`, `inferred`, `ambiguous`, `unmapped`, `not_applicable`. Hiện `inferred=0`.

Cột mới trên `messages`: `original_project`, `mapping_method`, `mapping_status`, `mapping_confidence`, `mapping_version`, `evidence_scope`, `evidence_reason`. Không sửa `text` vì DB không lưu raw text; không xoá dòng.

## 4. Mapping statistics

Đo sau remap + learn ngày 2026-12-25. Tổng message 19090.

| Trạng thái | Số message |
| --- | --- |
| verified | 9415 |
| inferred | 0 |
| ambiguous | 364 |
| unmapped | 9057 |
| not_applicable | 254 |

Nguyên nhân chính:

| Nguyên nhân | Số | Ý nghĩa |
| --- | --- | --- |
| encoded_workspace verified | 9371 | slug khớp đúng một repo |
| parent_session verified | 44 | subagent kế thừa parent đã map |
| Codex mất cwd / file lịch sử | 7116 | không xác định được repo |
| workspace token chưa có alias | 1749 | brandhub, PC3, H-Railway một phần, … |
| thiếu metadata | 192 | không có workspace/cwd |
| H-Railway / token cha nhiều repo | 364 | ambiguous, không gán |
| Codex cwd không thuộc repo config | 246 | hội thoại chung, not_applicable |
| scratch | 8 | not_applicable |

Unmapped theo định nghĩa cũ (project không thuộc config) trước tuần 2: 9674. Sau tuần 2 doctor đếm `unmapped+ambiguous` = 9421. Không ép unmapped về 0.

Codex live user hiện tại: 6 file (1 JSONL + 5 ZST), 282 tin path `huuth`. Latest local 2026-11-06. Có `thread-writer-locks` phiên mới hơn nhưng không có JSONL export. Không giả lập transcript.

## 5. Dedup strategy

Giữ tuần 1:

- Exact duplicate cùng `source_path`+`native_id`: 0
- Grok mirror Cursor cùng session+hash: `independent=0`
- Bản `.jsonl.zst` trùng bản thường: `independent=0`
- Cùng session Cursor/Grok nhưng hash lệch: suspected, không merge

`independent=0` = 5360 vì 5122 mirror Grok + 238 bản ZST Codex. Exact = 0 vì mỗi dòng vẫn là một raw event riêng nguồn/file; dedup tuần 1 không xoá bản sao, chỉ hạ cờ independent.

Suspected sessions: 927. Không đổi suspected thành independent.

Thiếu `native_id`: 8690. Không tạo native_id giả khi remap. Learn chỉ gán id nội bộ `session|index|hash` khi parse lại file còn trên đĩa.

False positive đã giữ: cùng câu "tiếp tục" ở hai session vẫn là hai evidence. Có test.

## 6. Evidence eligibility

| Metric | Số | Ngữ nghĩa |
| --- | --- | --- |
| raw messages | 19090 | mọi dòng đã lưu |
| independent | 13730 | không phải mirror/zst trùng |
| eligible global | 13453 | gồm cả tin project; dùng cho preference chung |
| eligible project | 4719 | mapping verified, không subagent, independent |
| historical | 8266 | independent thiếu native_id; chồng với eligible, không loại chỉ vì thiếu native_id |
| ambiguous | 206 | mapping ambiguous |
| excluded | 5431 | mirror/zst hoặc subagent |

Project-specific candidate chỉ lấy mapping verified. Unmapped independent vẫn có thể vào preference global.

Subagent không mặc định là lời người dùng trực tiếp.

## 7. Candidate lifecycle

Trạng thái dùng: `insufficient`, `pending_review`, `conflicting`, `promoted`, `rejected`. Không tự promote/reject.

Đếm: một `(pattern, session, text_hash)` tối đa một evidence. Mirror không tăng điểm. Raw match không phải confidence duy nhất.

Sau re-extract: 17 LP trong `review-candidates`. `candidates.jsonl` 21 dòng vì gồm cả RP-* từ review GitHub.

Approved giữ 7 rule UR-*. `overrides.json` không bị ghi đè bởi remap.

## 8. Extraction version

- `NOISE_VERSION=noise-4`
- `EXTRACT_VERSION=extract-2`
- `MAPPING_VERSION=map-2`
- Schema 3

Regex LP-NGAN / LP-KHONG-NGAN không cùng kích hoạt trên một mệnh đề đơn nghĩa. Câu nhiều scope như "phân tích chi tiết nhưng kết luận ngắn" giữ cả hai vì khác phần.

Copied prompt, câu hỏi, code fence, quote README không thành preference.

Bộ 25 câu tiếng Việt nằm trong `tests/test_week2.py`. Precision trên fixture đó = 25/25 case đã gắn expected. Không suy accuracy trên 19090 tin thật.

## 9. Conflict resolution

Còn conflict `LP-NGAN` vs `LP-KHONG-NGAN`.

- LP-NGAN: 19 session, 21 independent, last 2026-12-25
- LP-KHONG-NGAN: 8 session, 9 independent, last 2026-12-18

Không last-write-wins. Rule đã approve UR-NGAN vẫn nằm L1 vì đó là quyết định user, tách khỏi candidate.

Lệnh: `python -m personal_harness conflicts`

## 10. Context L1/L2/L3

- L1 `data/generated/global.md`: 1068 ký tự. Chỉ 7 rule đã approve. Ước lượng token ≈ ký tự/4, khoảng 270 token.
- L2 harness2: 2675 ký tự, khoảng 670 token. Không chứa RailwayPatrol, không chứa candidate.
- Repo chưa có overview: ghi "chưa có overview L2", không bịa kiến trúc.
- L3: tham chiếu `projects/<repo>` và `developer_knowledge/PROJECT_PROFILES/<repo>.md` nếu file tồn tại.

Không cắt rule đã approve khi vượt ngân sách L1.

## 11. Incremental sync

So hash nội dung trước khi ghi. Atomic write. Không ghi timestamp vào context.

Hai tick thật liên tiếp sau khi dữ liệu ổn định:

- Tick 1: `messages_inserted=0`, DB 19090→19090, `contexts_changed=46`
- Tick 2: `messages_inserted=0`, DB giữ 19090, `contexts_changed=0`, `contexts_unchanged=47`
- Hash và mtime `harness2/context.md` giữ `ea503b99506f` / `1798188250.096`

Tick log append JSON, còn lịch sử cũ.

## 12. Developer knowledge integration

| Lớp | Nguồn | Được vào context? |
| --- | --- | --- |
| Observed facts | SQLite, inventory, source đã đọc | L2 nếu đã kiểm |
| Inferred preferences | candidate LP-* | không, chờ review |
| Approved rules | `memory/preferences.jsonl` status=promoted | L1 |
| Repository knowledge | overview / developer_knowledge | L2/L3 đúng repo |

Không nhập hàng loạt developer_knowledge vào SQLite. Không biến inferred thành rule.

## 13. Windows/WSL2 assessment

| Thành phần | Phân loại |
| --- | --- |
| personal-harness CLI, SQLite, tick, doctor | Windows native verified |
| Scheduled Task 30 phút | Windows native verified |
| Python 3.13.2 / `py` | Windows native verified |
| Harness² `requires-python >=3.12,<3.14`, classifier POSIX | Windows native limited |
| Docker Desktop | đã có, `docker info` chạy được; không dùng trong tuần 2 |
| WSL2 | có distro `docker-desktop` Running; distro Linux đầy đủ chưa kiểm |
| OpenCode / WorkBuddy Docker | Linux/WSL2 recommended |
| Benchmark Harness² | Linux required theo docs upstream; chưa chạy |
| GitNexus | không thấy index local; không thành dependency |

Mô hình đề xuất: personal-harness chạy Windows native. Benchmark Harness² để Linux hoặc WSL2 khi user yêu cầu. Không cài thêm Docker/WSL trong tuần này.

## 14. CLI đã kiểm chứng

PowerShell, cwd `E:\TuanNM\harness2\personal-harness`:

```
$env:PYTHONPATH = 'E:\TuanNM\harness2\personal-harness'
python -m personal_harness selfcheck
python -m personal_harness doctor
python -m personal_harness remap --dry-run
python -m personal_harness remap
python -m personal_harness remap --rollback
python -m personal_harness learn --source local
python -m personal_harness report
python -m personal_harness review-candidates
python -m personal_harness conflicts
python -m personal_harness today
python -m personal_harness ask hôm nay học được gì
python -m personal_harness sync
python -m personal_harness tick
python -m personal_harness context-show --cwd E:\TuanNM\harness2
python -m personal_harness decide "chấp nhận LP-NGAN"
python -m personal_harness decide "bỏ LP-NGAN"
```

## 15. Before/after metrics

Baseline tuần 2 đo trước migration, 2026-12-25:

| Metric | Before | After |
| --- | --- | --- |
| Total messages | 19089 | 19090 |
| Independent | 13729 | 13730 |
| Non-independent | 5360 | 5360 |
| Unmapped (định nghĩa cũ) | 9674 | 9421 nếu cộng unmapped+ambiguous |
| Verified mapped | 9415 project thuộc config | 9415 mapping verified |
| Empty project | 7554 | 7562 |
| Missing native_id | 8690 | 8690 |
| Suspected sessions | 927 | 927 |
| Hits | 491 | 473 |
| Approved | 7 | 7 |
| Candidate LP review | 22 dòng file cũ | 17 LP trên CLI |
| Schema | 2 | 3 |

Tăng 1 message là tin Cursor mới trong lúc learn, không phải remap.

## 16. Test results

`python -m personal_harness selfcheck`: 56 tests, OK.

Smoke thật: remap dry-run, remap lần 2 `changed=0`, learn lần 2 đọc 0 file, hai tick inserted 0, tick 2 `contexts_changed=0`.

Concurrent tick: fixture hai process trên DB tạm, không đụng DB production.

## 17. Known limitations

- 9057 unmapped + 364 ambiguous. Phần lớn Codex lịch sử mất file nên mất cwd.
- 8690 tin thiếu native_id.
- 927 suspected session chưa đủ hash để merge.
- Codex không xuất JSONL cho mọi phiên; sqlite history chưa ingest.
- Re-extract không đọc lại file đã mất; hits cũ của file missing có thể còn pattern tuần 1.
- Hầu hết repo chưa có L2 overview.
- `context-show` chỉ in L2, chưa in L1/L3.
- Learn unchanged vẫn mất khoảng 2 phút vì hash file.
- GitNexus chưa đánh giá trên index local.

## 18. Rollback

1. Không reset git hàng loạt.
2. Mapping: `python -m personal_harness remap --rollback` nếu còn `data/mapping-snapshot.json`.
3. DB tuần 2: copy `data/personal.sqlite.bak-week2` đè `data/personal.sqlite` khi không còn process giữ file.
4. DB tuần 1: `data/personal.sqlite.bak-week1` — không ghi đè file backup này.
5. Task: `data/tick-task-backup.xml` nếu cần tạo lại `PersonalHarnessTick`.

## 19. Bước tiếp theo

1. User review conflict LP-NGAN / LP-KHONG-NGAN và các candidate pending.
2. Bổ sung alias chỉ khi có root/cwd kiểm được, ví dụ brandhub nếu xác nhận path.
3. Nếu Codex tiếp tục không xuất JSONL: adapter sqlite read-only, không đụng credential.
4. Viết L2 tối thiểu cho repo đang làm việc, không copy RailwayPatrol.
5. Để benchmark Harness² trên WSL2/Linux khi được yêu cầu.
