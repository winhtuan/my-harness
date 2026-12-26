# Preference discovery

Discovery tìm preference ngoài regex LP/RP. Không gọi LLM. Không tự approve.

## Architecture

Luồng:

Observation → Candidate → Proposal → User approval → Approved rule → Generated context

- `learn.py` ingest message như trước.
- `discovery.py` đọc lại transcript hợp lệ, tách clause user-authored, gom cụm, chấm điểm.
- `cli.py` lệnh `discover-habits`, `habits`, `proposals`, `decide DISC-...`.
- Tick gọi `maybe_discover` sau `classify_hits`.
- Rule đã approve vào L1 nếu scope personal/global, vào L2 nếu scope project.

## Supported sources

Inventory 8 thư mục dưới `Path.home()`: `.claude`, `.codeium`, `.codex`, `.cursor`, `.gemini`, `.grok`, `.grokbot`, `.agents`.

Chỉ đọc file conversation đã inventory. Bỏ secret, cache, sqlite không có schema hội thoại rõ.

`.grok` có thể mirror Cursor. Evidence độc lập dựa `independent=1`.

## Eligibility model

Message dùng được khi `independent=1` và `evidence_scope` là `global` hoặc `project`.

Bỏ copied prompt, checklist dài, TASK/ROLE dài, code block, quote, self-generated personal-harness, one-time instruction.

Nếu message dán báo cáo, chỉ giữ đoạn user ngắn ở đầu/cuối khi ranh giới đủ rõ.

## Text normalization

Unicode NFC. Giữ dấu tiếng Việt. Placeholder cho path, UUID, URL, số dài. Không xóa phủ định.

## Phrase mining

Tách câu/mệnh đề. Giữ clause có imperative, correction, hoặc động từ yêu cầu. Lọc stopword, câu hỏi, boilerplate agent.

## Similarity algorithm

Token content + Jaccard. Inverted index theo token. Không so mọi cặp message.

Cùng polarity mới được gom. Jaccard >= 0.55, hoặc chung token định danh hiếm (`pathlib`, `thang_du_lieu`) và Jaccard >= 0.15. Không gộp chỉ vì chung động từ tiếng Việt như `chuyển`.

Đây là lexical similarity, không phải semantic equivalence.

## Clustering

Union-find trên clause_key. Candidate ID = `DISC-` + sha1(cluster key)[:8].

## Correction mining

Clause khớp mẫu correction, hoặc message `is_correction=1`. Không lấy lời assistant làm evidence.

Câu phủ định mơ hồ không đủ ngữ cảnh thì không thành ready proposal.

## Sequence mining

Dùng `record_index` trong session. Nếu mọi index = 0 thì bỏ qua. Chỉ đếm chuỗi hành động user quan sát được, lặp từ 3 session.

## Evidence model

`discovery_obs` giữ message_id, session, ngày `seen`, project, excerpt ngắn. Không lưu transcript thô.

Một message + một clause_key = một observation.

## Scoring

`sessions*2 + days + repos*0.5 + corrections*1.5 - opposing*2`. Trừ điểm nếu similar/rejected.

Score không phải xác suất.

## Candidate lifecycle

`insufficient` → `emerging` → `ready_for_review`. User mới được `approve` / `reject` / `defer`.

Ready cần >= 3 session, >= 2 ngày, preference-like, scope rõ, không opposing.

Rejected không tự hồi sinh. Decision lưu `discovery_decisions`. Rebuild không xóa decision.

## Decision workflow

```
python -m personal_harness proposals --show DISC-xxxxxxxx
python -m personal_harness decide DISC-xxxxxxxx approve
python -m personal_harness decide DISC-xxxxxxxx reject
python -m personal_harness decide DISC-xxxxxxxx defer
python -m personal_harness decide DISC-xxxxxxxx edit Rule mới
python -m personal_harness decide DISC-xxxxxxxx scope project Alpha
python -m personal_harness decide DISC-xxxxxxxx merge DISC-yyyyyyyy
```

## Incremental processing

- Tick không có message mới: bỏ discovery.
- Có message mới: chỉ đọc message `ingested_at` sau lần discovery trước, rồi rebuild candidate từ obs.
- `--full` hoặc đổi `EXTRACTOR_VERSION`: đọc lại toàn bộ eligible.

Không dùng `ingested_at` để suy luận thời điểm preference lịch sử. Drift dùng `seen`.

## Database schema

Schema 6. Observation bền nằm trong `discovery_obs`. Backup `personal.sqlite.bak-durable` trước migrate 5→6. Chi tiết: `DURABLE_MEMORY.md`.

## Performance

No-change tick bỏ discovery. Full historical đọc lại transcript eligible, kể cả `.jsonl.zst` qua cùng `_iter_lines` của learn.

## Known limitations

- Không hiểu paraphrase không chồng token.
- `seen` chỉ có ngày, không có giờ.
- Một phần transcript có thể không khớp hash khi đọc lại.
- Sequence chỉ tin cậy khi `record_index` tăng trong session.
- Không calibration xác suất.

## CLI usage

```
python -m personal_harness discover-habits --dry-run
python -m personal_harness discover-habits --full
python -m personal_harness habits
python -m personal_harness habits --new
python -m personal_harness habits --emerging
python -m personal_harness habits --conflicts
python -m personal_harness habits --repo harness2
python -m personal_harness proposals --top 10
```

## Rollback instructions

1. Tắt tick nếu cần: `python -m personal_harness disable`
2. Copy `data/personal.sqlite.bak-disc` đè `data/personal.sqlite` nếu phải về schema 4.
3. Không xóa `memory/preferences.jsonl` nếu chưa backup. 7 rule UR-* phải giữ nguyên.
4. Discovery không sửa transcript nguồn.
