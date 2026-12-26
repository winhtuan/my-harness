# Độ phủ dữ liệu

Coverage lấy từ inventory lần discover/learn gần nhất, không dùng snapshot máy cũ.

| Source | Discovered | Eligible | Parsed | Sessions | Messages | Latest message | Last scan | Errors | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| grok | 964 | 964 | 964 | 936 | 5306 | 2026-12-25 | 2026-12-26T04:59:03+00:00 | 0 | healthy |
| grokbot | 0 | 0 | 0 | 0 | 0 |  | 2026-12-26T04:59:03+00:00 | 0 | no_new_data |
| hf-cli | 0 | 0 | 0 | 0 | 0 |  | 2026-12-26T04:59:03+00:00 | 0 | source_missing |
| agents | 0 | 0 | 0 | 0 | 0 |  | 2026-12-26T04:59:03+00:00 | 0 | no_new_data |
| antigravity_cockpit | 0 | 0 | 0 | 0 | 0 |  | 2026-12-26T04:59:03+00:00 | 0 | source_missing |
| antigravity-ide | 0 | 0 | 0 | 0 | 0 |  | 2026-12-26T04:59:03+00:00 | 0 | source_missing |
| brandhub | 0 | 0 | 0 | 0 | 0 |  | 2026-12-26T04:59:03+00:00 | 0 | source_missing |
| claude | 1 | 1 | 1 | 76 | 1093 | 2026-12-24 | 2026-12-26T04:59:03+00:00 | 0 | healthy |
| claude-mem | 0 | 0 | 0 | 0 | 0 |  | 2026-12-26T04:59:03+00:00 | 0 | source_missing |
| codeium | 0 | 0 | 0 | 0 | 0 |  | 2026-12-26T04:59:03+00:00 | 0 | no_new_data |
| codex | 6 | 6 | 6 | 492 | 7362 | 2026-12-18 | 2026-12-26T04:59:03+00:00 | 0 | healthy |
| copilot | 0 | 0 | 0 | 1 | 1 | 2026-10-30 | 2026-12-26T04:59:03+00:00 | 0 | source_missing |
| cursor | 987 | 987 | 987 | 945 | 5336 | 2026-12-26 | 2026-12-26T04:59:03+00:00 | 0 | healthy |
| cursor-agents | 0 | 0 | 0 | 0 | 0 |  | 2026-12-26T04:59:03+00:00 | 0 | source_missing |
| gemini | 3 | 3 | 3 | 4 | 22 | 2026-12-26 | 2026-12-26T04:59:03+00:00 | 0 | healthy |
| antigravity | 3 | 3 | 3 | 4 | 22 | 2026-12-26 | 2026-12-26T04:59:03+00:00 | 0 | healthy |

- Bản ghi tin độc lập (independent=1): 13760.
- Phiên độc lập: 1527.
- Mirror Cursor/Grok (independent=0): 5360.
- Session nghi trùng: 927.
- Exact duplicate cùng file: 0.
- Tin chưa map repo: 9434.
- File đọc lần local gần nhất: 0, không đổi: 1961, lỗi: 0.
- File mới: 0, sửa: 0, partial: 0, missing: 3.
- PR đã lấy: 11. Nhận xét reviewer đã lưu: 10.
- Khoảng ngày tin nhắn: 2026-03-03 → 2026-12-26.

## Không đọc được hoặc cố ý bỏ

- File tên chứa credential, token, cookie, oauth, pem, key: không mở.
- SQLite hội thoại Antigravity (`conversations/*.db`) không giải mã. Chỉ đọc `transcript.jsonl` nếu có.
- `transcript_full` và thư mục `chunks` bị bỏ vì trùng `transcript.jsonl`.
- Cache, venv, extension, trình duyệt, model weights không thuộc phạm vi.
- Bản sao Cursor/Grok giữ provenance cả hai nguồn; evidence độc lập chỉ tính một lần.
- Cùng một câu ở hai session khác nhau vẫn là hai sự kiện.
