# Chỉ mục bằng chứng

Không chép source hay nội dung chat đầy đủ. Không ghi secret.

## Path máy

| Cũ | Mới | Trạng thái |
| --- | --- | --- |
| H:/Railway/RailwayPatrol | D:/php_workspace/RailwayPatrol | Confirmed |
| H:/Railway/patrol_speaker | D:/python_workspace/speaker-pyside6/patrol_speaker | Confirmed |
| H:/Railway/harness2 | E:/TuanNM/harness2 | Confirmed |
| H:/Railway/RUN | E:/TuanNM/RUN | Confirmed |
| H:/Railway/docs/Deep_Business-Rules | E:/TuanNM/docs/Deep_Business-Rules | Confirmed |
| H:/Railway/docs/Ban_Giao_Ky_Thuat | E:/TuanNM/docs/Ban_Giao_Ky_Thuat | Confirmed |

## Source

| Pattern | File | Mức |
| --- | --- | --- |
| Setting theo công ty + Redis | `app/Repositories/SettingRepository.php`, `CacheSettingService.php` | Confirmed |
| Loa mặc định tắt | `PatrolAlertService::isStationAudioEnabled` | Confirmed |
| config chỉ là default | `config/app.php` khối `settings` và comment patrol_alerts | Confirmed |
| Controller API còn dày | `ApiRequestcontroller.php` | Confirmed |
| Test Redis fake | `tests/Unit/StationAudioSettingTest.php` | Confirmed |
| Test copy loa | `tests/Unit/PatrolAlertTextBuilderTest.php` | Confirmed |
| Test JS map | `tests/js/patrol-map-flags.test.js` | Confirmed |
| Test GPS/ca | `tests/Unit/SendLocationsLogicTest.php` | Confirmed |
| Legacy test | `tests/Unit/MapSeviceTest.php` | Confirmed |
| HRM controller-repository | `adonis-hrm/app/controllers/nghi_pheps_controller.ts` | Confirmed |
| Speaker một file + .env | `patrol_speaker.py` | Confirmed |
| Edge 2 vạch | `dem-va-hau-kiem-tren-tau/docs/kien-truc-nghiep-vu.md` | Confirmed |
| Android unit test | `tuan-duong-android/app/src/test/.../LocationMovementHelperTest.java` | Confirmed |
| Cột `longtitude` | `RailwayPatrol/app/Services/Map.php` | Confirmed |
| Cron mỗi phút | `RailwayPatrol/app/Console/Kernel.php` | Confirmed |
| GPS normalize | `PatrolLocationRepository::normalizeLocations` | Confirmed |
| Locale `vn` | `RailwayPatrol/config/app.php` | Confirmed |
| Mix không gồm map JS | `RailwayPatrol/webpack.mix.js`, `public/js/patrol-map.js` | Confirmed |
| FE Jest mỏng | `hrm-fe-v2/src/pages/nghi-phep/tinhSoNgayNghi.test.ts` | Confirmed |
| Edge pytest | `dem-va-hau-kiem-tren-tau/tests/counting/test_module5_counting_engine.py` | Confirmed |

## Git

| Commit | Ý | Mức |
| --- | --- | --- |
| RailwayPatrol `d2ecd3c` #31 | audio alert + unit test | Confirmed |
| `06be0f7` #39 | chuyển flag công ty sang DB/Redis + test | Confirmed |
| `748050c` #41 | xóa popup, sửa test | Confirmed |
| `54141ba` #42 | ngưỡng tốc độ, đụng Map + test | Confirmed |
| adonis-hrm `1a9afcd`, `3c8f43f` | đổi lương + cập nhật unit test | Confirmed |
| patrol_speaker `96f4f43`..`13c4b88` | TTS, cooldown, cài đặt | Confirmed |

Tác giả RailwayPatrol gần đây: Nguyễn Minh Tuấn. Nhiều commit trước: Thien.

## Session

| Session | Ý người dùng | Mức |
| --- | --- | --- |
| Grok RailwayPatrol `b5476bc3` | GPS batch phải xét từng điểm theo ca; sendLocations phải test chặt; ghi HTML luồng | Confirmed |
| Grok RailwayPatrol `8d511428` | hỏi flag theo công ty có đang nằm `.env` | Confirmed |
| Grok RailwayPatrol `01b7b128` | TTL active tuần đường vs ngủ quên | Confirmed |
| Grok speaker `4bf56a77` | TTS lúc đầu chạy rồi im; log/âm lượng | Confirmed |
| Grok android `051deb07` | API ack 404, đối chiếu docs | Confirmed |
| Grok hrm-fe `0c3bd0db` | làm sai view thì revert; không xóa view upload | Confirmed |
| Grok hrm-fe `001c0a5f` | 403 không được logout hàng loạt | Confirmed |
| Grok adonis-hrm `03c05b15` | lỗi binding query production, muốn rule tránh lặp | Confirmed |
| Grok RailwayPatrol `b5476bc3` | không hardcode 45 phút, đã có cài đặt theo công ty | Confirmed |
| Grok android `ad627d1c` | APK cài trực tiếp, không lên CH Play | Confirmed |
| Grok RailwayPatrol `6ff52476` | chống over-engineer, chỉ cần check first_time | Confirmed |
| Grok hrm-fe `fee56646` | dùng thứ tự từ API, bỏ sort FE thừa | Confirmed |
| Grok hrm-fe `a7dde8dc` | không sửa form danh sách khi yêu cầu form khác | Confirmed |
| Grok adonis-hrm `0a1f9189` | tạo doc HTML cho FE | Confirmed |
| Codex sessions | 6 file `.jsonl.zst` chưa giải nén | Uncertain |

## Reviewer

- lehuuthien2 PR #31: cài đặt theo công ty, không hardcode chung. Confirmed trong `personal-harness/reports/github-review-analysis.md`.
- Các checklist RP-* trong personal-harness vẫn là candidate, chưa promote.

## Giới hạn

- GitNexus query RailwayPatrol lỗi FTS/OpenSSL trên máy này; khảo sát bằng đọc file + git.
- Codex sessions có trên đĩa nhưng mẫu chính lấy từ Grok transcripts 2026-12.
- Không đọc `.env`, token, `google-services.json`.
- Không chạy test suite trong giai đoạn nghiên cứu read-only.
- 132 marker gồm project lồng; profile sâu tập trung repo 2026.
