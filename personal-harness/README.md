# Personal harness

Lát cắt học từ log máy này, review GitHub và git local. Không sửa harness2 upstream.

```
python -m personal_harness discover
python -m personal_harness learn --source local
python -m personal_harness learn --source github
python -m personal_harness learn --source git
python -m personal_harness learn --incremental
python -m personal_harness review-candidates
python -m personal_harness report
python -m personal_harness sync --dry-run
python -m personal_harness sync
python -m personal_harness rollback
python -m personal_harness selfcheck
python -m personal_harness doctor
python -m personal_harness remap --dry-run
python -m personal_harness remap
python -m personal_harness today
python -m personal_harness conflicts
python -m personal_harness ask từ khóa
python -m personal_harness context-show
python -m personal_harness decide "chấp nhận LP-NGAN"
python -m personal_harness discover-habits --dry-run
python -m personal_harness discover-habits --full
python -m personal_harness habits --new
python -m personal_harness proposals --top 10
python -m personal_harness decide DISC-xxxxxxxx approve
python -m personal_harness observations --backfill --dry-run
python -m personal_harness observations --coverage
python -m personal_harness review-pack --pending
python -m personal_harness import-proposals data/review-packs/semantic-proposals.json --dry-run
```

Schema hiện tại: 6. Mapping repo không đoán theo tên thư mục. Candidate không tự thành rule. Discovery: `docs/PREFERENCE_DISCOVERY.md`. Durable memory: `docs/DURABLE_MEMORY.md`.


`data/` và `memory/` nằm trong gitignore. File markdown ở `profile/`, `rules/`, `projects/`, `reports/` là phần kiến thức đã rút, không phải log thô.

`learn` mặc định chạy tăng dần: file không đổi thì không đọc lại. `--full` đọc lại từ đầu.

Bật tự nạp quy tắc khi mở terminal mới:

```
python -m personal_harness enable
```

Tắt và gỡ khối đã chèn: `python -m personal_harness disable`. Lệnh gốc vẫn chạy nếu harness lỗi. Lịch 30 phút tên `PersonalHarnessTick`.

Claude Code đọc `~/.claude/CLAUDE.md` và hook `SessionStart` trong `~/.claude/settings.json`. Hook chỉ đọc `data/generated`, không gọi model.

Cụm từ trong log ở trạng thái candidate. Chốt thành quy tắc bằng `overrides.json`:

```json
{"promote": ["LP-NGAN"], "reject": []}
```
