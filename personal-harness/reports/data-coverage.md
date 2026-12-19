# Độ phủ dữ liệu

Số liệu lấy từ lần chạy gần nhất. File cache, venv, extension và profile trình duyệt không được tính.

| Agent | Có thư mục | Hội thoại | SQLite | Skill | Dung lượng hội thoại | Phiên | Tin người dùng | Từ | Đến |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| grok | có | 5 | 16 | 0 | 1450175 byte | 6 | 138 | 2026-12-16 | 2026-12-18 |
| hf-cli | có | 0 | 0 | 0 | 0 byte | 0 | 0 |  |  |
| agents | có | 0 | 0 | 52 | 0 byte | 0 | 0 |  |  |
| antigravity_cockpit | có | 0 | 0 | 0 | 0 byte | 0 | 0 |  |  |
| antigravity-ide | có | 0 | 0 | 0 | 0 byte | 0 | 0 |  |  |
| brandhub | có | 0 | 0 | 0 | 0 byte | 0 | 0 |  |  |
| claude | có | 56 | 0 | 92 | 216900566 byte | 75 | 924 | 2026-07-24 | 2026-11-26 |
| claude-mem | có | 0 | 0 | 0 | 0 byte | 0 | 0 |  |  |
| codex | có | 571 | 14 | 18 | 568547294 byte | 486 | 6332 | 2026-06-07 | 2026-12-18 |
| copilot | có | 1 | 0 | 0 | 178594 byte | 1 | 1 | 2026-10-30 | 2026-10-30 |
| cursor | có | 12 | 1 | 26 | 1574733 byte | 4 | 140 | 2026-12-16 | 2026-12-19 |
| cursor-agents | có | 0 | 0 | 0 | 0 byte | 0 | 0 |  |  |
| gemini | có | 226 | 250 | 58 | 97403171 byte | 1 | 1 | 2026-10-22 | 2026-10-22 |

- Bản ghi tin (session + nội dung): 7851. Câu khác nhau: 7408.
- Lượt đứng sau tin đầu tiên trong phiên: 7265. Đây không phải số lần chê agent.
- Khoảng ngày theo timestamp tin nhắn: 2026-06-07 → 2026-12-19.
- Độ dài tin (p50/p90 ký tự): 1297 / 7552.
- File hội thoại đọc ở lần local gần nhất: 2, bỏ qua vì không đổi: 889, lỗi đọc: 0.
- PR đã lấy: 8. Nhận xét reviewer đã lưu: 10.

## Không đọc được hoặc cố ý bỏ

- File tên chứa credential, token, cookie, oauth, pem, key: không mở.
- SQLite hội thoại Antigravity (`conversations/*.db`) là blob nhị phân. Không thêm thư viện giải mã.
- `transcript_full` và thư mục `chunks` bị bỏ vì trùng `transcript.jsonl`.
- Cache, venv, extension, trình duyệt, model weights không thuộc phạm vi.
- Skill và AGENTS.md có sẵn được đếm, không biến thành sở thích của người dùng.
- Bản sao transcript giữa Cursor và Grok được gộp bằng session id và hash nội dung khi tính tổng duy nhất. Cột từng agent vẫn đếm riêng.
- Cùng một câu trong một phiên chỉ tính một lần.
