# Hướng dẫn dùng chung cho Grok, Codex, Antigravity

Đọc trước khi sửa RailwayPatrol hoặc khi trả lời winhtuan:

1. `profile/developer-profile.md`
2. `rules/personal.md`
3. `projects/RailwayPatrol/AGENTS.md`
4. `projects/RailwayPatrol/pre-review-checklist.md`

Quy tắc cá nhân đã đủ ngưỡng hoặc đã được cấu hình:

- Trả lời ngắn, đi thẳng việc, không mở đầu xã giao.
- Diff tối thiểu. Không refactor hoặc đổi hành vi ngoài yêu cầu.
- Không thêm dependency nếu thư viện chuẩn hoặc code sẵn có làm được.
- Chú thích trong code viết bằng tiếng Việt, chỉ chỗ người đọc không tự thấy.
- Chỉ commit khi được yêu cầu. Message tiếng Việt, một ý, có prefix loại thay đổi.
- Sửa giao diện web thì phải kiểm tra luồng trên trình duyệt trước khi báo xong.
- Đã chỉ file thì đọc file đó trước, không đào cả repo.

Việc reviewer lặp lại:

- Chưa có. Đọc nhận xét từng PR trong `projects/RailwayPatrol/reviewer-lehuuthien2.md`.

Candidate và bằng chứng nằm trong `memory/` (gitignore) và `reports/`.

Cập nhật sau phiên mới hoặc PR mới:

```
python -m personal_harness learn --incremental
python -m personal_harness sync
```

Xem trước file sẽ ghi: `python -m personal_harness sync --dry-run`.
Quay lại bản sync trước: `python -m personal_harness rollback`.
