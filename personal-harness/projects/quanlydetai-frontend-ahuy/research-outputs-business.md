# Nghiệp vụ Kết quả NCKH (`/research-outputs/all`)

Ghi chú đối chiếu từ code FE + BE. Khi chỉnh sửa UX/UI, giữ nguyên hành vi hiện tại ở mục 5 cho đến khi người hướng dẫn chốt lại.

## 1. Vai trò & Phân quyền

- Màn hình quản trị toàn trường: `/research-outputs/:rootTypeKey` (`all` hoặc `id` nhóm gốc cấp 1), form `/research-outputs/new` và `/research-outputs/edit/:id`. Tách biệt với màn hình cá nhân `/profile/me` (NCV tự kê khai).
- Quyền FE (`src/access.ts`) / BE (`/api/admin/publications`):
  - `canViewResearchOutputs` / `publication.view` (FE cho phép thêm `profile.view_all`): xem menu, danh sách, modal Điểm/giờ.
  - `canCreateResearchOutput` / `publication.create`: thêm mới.
  - `canUpdateResearchOutput` / `publication.update`: sửa (`Kiểm tra`) & lưu danh sách tác giả.
  - `canDeleteResearchOutput` / `publication.delete`: xóa.
  - `canReviewResearchOutput` / `publication.review`: yêu cầu hiệu chỉnh.
  - `canApproveResearchOutput` / `publication.approve`: duyệt.
- Quyền truy cập phía NCV (`publication_access_service.ts`): chủ bài (`publications.profile_id`) được xem/sửa/xóa; đồng tác giả (`publication_authors.profile_id`) chỉ được xem và được cộng KPI.
- Module quản lý (`/research-outputs`): danh sách tác giả bắt đầu trống, bắt buộc có ít nhất 1 tác giả liên kết NCV (`profile_id`); BE tự loại `profile_id` thuộc tài khoản Admin.

## 2. Cây danh mục 3 cấp QĐ 1883 & Kỳ lọc

- Cây `research_output_types`: Cấp 1 (Nhóm gốc) → Cấp 2 → **Cấp 3 (Mục lá)**. Mọi KQNC bắt buộc gắn 1 mục lá đang bật có quy tắc trong `research_output_rules` (`publication_research_type_service.ts`).
- Chu kỳ lọc mặc định: **Năm tài chính (`fiscal_year`) từ 01/04 → 31/03 năm sau**.
- Ngày hiệu lực: ưu tiên `publishedAt`, fallback `year`; không vượt quá `năm hiện tại + 1`.
- 11 nhóm theo mã QĐ 1883 (`researchOutputFormSchema.ts`):
  - **Công bố khoa học (Mục 1–5)** — chia giờ theo công thức n/p:
    - `INTL_ARTICLE` (`QD_R2..11`): bắt buộc Tên tạp chí, Link DOI, Link mức Q, Link danh mục uy tín, Ngày XB, File minh chứng.
    - `REPORT` (`QD_R12..13`): Ngày XB, File minh chứng.
    - `DOMESTIC_ARTICLE` (`QD_R14_P*`, `QD_R24`): Tên tạp chí, Ngày XB, File minh chứng (+ `hdgsnnScore > 0` nếu rule `HDGSNN_POINTS_TO_HOURS`).
    - `CONF_ISBN` (`QD_R15`): Tên hội thảo, ISBN, Ngày XB, File minh chứng.
  - **Sản phẩm khoa học khác (Mục 6–21)** — chia giờ theo **% đóng góp** (điều 1.4, tổng = 100%):
    - `BOOK` (`QD_R16..23`): ISBN, Ngày XB, File minh chứng, % đóng góp.
    - `PROJECT` (`QD_R25..31`): File minh chứng, % đóng góp (+ `acceptanceGrade` nếu rule `MULTIPLY_C`: `EXCELLENT` / `PASS_ON_TIME` / `PASS_LATE`).
    - `MENTOR` (`QD_R32..37`), `IP_TRANSFER` (`QD_R38..44`, bắt buộc % đóng góp), `INNOVATION` (`QD_R45..52`), `AWARD` (`QD_R53..74`): File minh chứng (+ % đóng góp khi nhiều người).

## 3. Công thức quy đổi giờ / điểm (`publication_strategy.ts`)

1. Giờ chuẩn `B0` theo `ruleKind`:
   - `FIXED` / `MULTIPLY_A`: `B0 = hours_value`
   - `HDGSNN_POINTS_TO_HOURS`: `B0 = hdgsnnScore × 600`
   - `MULTIPLY_C`: `B0 = hours_value × c` (`meta.c_map`; mặc định `EXCELLENT=1.1`, `PASS_ON_TIME=1.0`, `PASS_LATE=0.5`)
   - `BONUS_ADD`: `B0 = hours_value + hours_bonus`
2. Hệ số đơn vị `a` (khi `MULTIPLY_A`, `B = B0 × a`):
   - `chiTacGiaChinh` (mục 1–2): chỉ xét **tập tác giả liên hệ** (`isCorresponding`): tất cả ĐHĐN → `a = 2`; trong + ngoài ĐHĐN → `a = 1.5`; ngoài hết hoặc chưa tick liên hệ → `a = 1`.
   - `authors` (mục 3): xét **toàn bộ tác giả**: tất cả ĐHĐN → `a = 2`; có bất kỳ ai ngoài ĐHĐN → `a = 1`.
3. Chia theo tác giả:
   - Mục 1–5: `n = |tác giả đầu ∪ liên hệ|`, `p = tổng tác giả`. Nhóm chính: `B/(3n) + 2B/(3p)`; còn lại: `2B/(3p)`.
   - Mục 6+: chia theo `% đóng góp`.
4. Điều chỉnh cá nhân: tác giả **Nữ** `× 1.2` (tác giả nhập tay bắt buộc chọn giới tính); kiêm nhiệm ngoài ĐHĐN (`MIXED`) `× 0.5`. Tác giả ngoài ĐHĐN (`OUTSIDE`) vẫn hiển thị giờ/điểm trong breakdown.

## 4. Vòng đời `reviewStatus`

- `NEW` (Mới): khi tạo mới.
- `CORRECTION_REQUESTED` (Yêu cầu hiệu chỉnh): CB Phòng KH bấm `POST /api/admin/publications/:id/request-correction` kèm `reason` (tối đa 2000 ký tự). Nếu bài có `profileId`, BE gửi thông báo cho chủ hồ sơ.
- `CORRECTED` (Đã hiệu chỉnh): tự chuyển khi NCV chủ bài lưu sửa ở `/profile/me` lúc trạng thái là `CORRECTION_REQUESTED`; đồng thời xóa `correctionReason = null` và gửi thông báo ngược cho phía duyệt. (Admin sửa từ `/research-outputs/edit/:id` không tự đổi trạng thái.)
- `APPROVED` (Đã duyệt): CB Phòng KH bấm `POST /api/admin/publications/:id/approve`; xóa `correctionReason = null`.

## 5. Điểm nghiệp vụ chờ trao đổi với người hướng dẫn (hiện tại follow đúng code)

1. **KPI & Báo cáo chưa lọc `reviewStatus`**: `kpi_engine_service.ts` và `nckh_data_report_service.ts` hiện tính toàn bộ `Publication` trong kỳ (cả `NEW`, `CORRECTION_REQUESTED`, `CORRECTED`, `APPROVED`), khác với `ProjectProposal` có lọc `status = 'APPROVED'`.
   - *Cần hỏi*: Chỉ tính bài `APPROVED` hay tính tạm cả bài chưa duyệt?
2. **Bài đã `APPROVED` chưa khóa sửa/xóa phía NCV**: `publications_controller.ts` (`update`, `destroy`) và `profile/me/index.tsx` hiện không chặn khi `reviewStatus === 'APPROVED'`; sửa xong vẫn giữ nguyên `APPROVED`.
   - *Cần hỏi*: Khóa sửa/xóa sau khi `APPROVED` hay cho sửa và tự quay về `NEW`/`CORRECTED`?
3. **Bài do Admin tạo mới có `profile_id = null`**: `/research-outputs/new` không gửi `profileId` → khi `request-correction` không gửi thông báo cho ai (`if (pub.profileId != null)`) và không NCV nào sửa được bài ở `/profile/me` (chỉ Admin sửa).
   - *Cần hỏi*: Admin tạo mới có cần chọn người kê khai đại diện (`profileId`), hay chỉ Admin tự sửa?
4. **Mâu thuẫn "Lưu nháp" vs "Duyệt"**: `AdminPublicationFormFields.tsx` hiện Alert nói vẫn lưu nháp được khi chưa đủ trường `(*)`, nhưng `form/index.tsx` (`handleSave`) đang gọi `kiemTraDayDuDeDuyet` và chặn luôn nút Lưu. Ngược lại BE `POST /api/admin/publications/:id/approve` lại không kiểm tra lại đủ điều kiện QĐ 1883.
   - *Cần hỏi*: Có tách rõ Lưu nháp (không chặn trường `*`) và kiểm tra đủ điều kiện khi Duyệt (cả FE lẫn BE) không?
5. **Chưa lưu vết người duyệt & lịch sử hiệu chỉnh**: bảng `publications` chỉ có `review_status` và `correction_reason` (bị ghi đè `null` khi `CORRECTED` hoặc `APPROVED`); không có `approved_by`, `approved_at`, `reviewed_by`, `reviewed_at` hay bảng lịch sử vòng duyệt (chỉ có `audit_log_middleware` chung theo HTTP request).
   - *Cần hỏi*: Có cần bổ sung lưu vết người duyệt, thời điểm duyệt và lịch sử các lần yêu cầu hiệu chỉnh không?
