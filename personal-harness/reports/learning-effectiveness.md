# Learning effectiveness

Không chứa transcript thô hay secret.

## Funnel

- Raw messages: 19120
- Independent: 13760
- Eligible evidence: 13483
- Regex hits: 476
- Independent regex hits: 395
- Mirror/format duplicate: 5325
- Subagent excluded: 106
- Ambiguous mapping: 206
- Unmapped independent (vẫn global eligible nếu independent): 8493
- ingested_at đã biết: 34
- ingested_at chưa có (lịch sử): 19086
- seen 7 ngày: 892 (đơn vị ngày, không phải giờ ingest)
- seen 30 ngày: 2314

## Theo nguồn

| Source | Raw | Independent | Eligible |
| --- | ---: | ---: | ---: |
| claude | 1093 | 1093 | 1089 |
| codex | 7362 | 7124 | 7124 |
| copilot | 1 | 1 | 1 |
| cursor | 5336 | 5336 | 5130 |
| gemini | 22 | 22 | 22 |
| grok | 5306 | 184 | 117 |

## Candidate

| ID | Status | Raw | Sessions | Days | Repos | Independent | Blocking |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| LP-LAM-LAI | pending_review | 87 | 54 | 44 | 8 | 73 | đủ session, chờ review; không tự promote |
| LP-NGAN | conflicting | 32 | 19 | 13 | 7 | 21 | xung đột cặp LP-NGAN/LP-KHONG-NGAN |
| LP-DON-GIAN | pending_review | 26 | 5 | 5 | 4 | 5 | đủ session, chờ review; không tự promote |
| LP-DOC-CODE | pending_review | 28 | 17 | 14 | 5 | 21 | đủ session, chờ review; không tự promote |
| LP-PHAM-VI | pending_review | 34 | 18 | 15 | 1 | 30 | đủ session, chờ review; không tự promote |
| LP-KHONG-FILE | no_match | 0 | 0 | 0 | 0 | 0 | regex 0 hit |
| LP-NGHIEP-VU | no_eligible | 4 | 0 | 0 | 0 | 0 | raw hit nhưng không đủ evidence độc lập/scope |
| LP-HARDCODE | pending_review | 55 | 24 | 19 | 4 | 53 | đủ session, chờ review; không tự promote |
| LP-DEPENDENCY | pending_review | 7 | 5 | 4 | 2 | 7 | đủ session, chờ review; không tự promote |
| LP-TAI-SU-DUNG | pending_review | 41 | 16 | 11 | 2 | 16 | đủ session, chờ review; không tự promote |
| LP-KIEM-TRA | pending_review | 5 | 3 | 3 | 1 | 3 | đủ session, chờ review; không tự promote |
| LP-PRODUCTION | pending_review | 19 | 5 | 5 | 3 | 5 | đủ session, chờ review; không tự promote |
| LP-NGUYEN-NHAN | pending_review | 15 | 6 | 6 | 2 | 7 | đủ session, chờ review; không tự promote |
| LP-BANG-CHUNG | pending_review | 66 | 25 | 20 | 4 | 32 | đủ session, chờ review; không tự promote |
| LP-TRUNG | pending_review | 24 | 11 | 9 | 1 | 14 | đủ session, chờ review; không tự promote |
| LP-TU-TIM | pending_review | 6 | 2 | 2 | 2 | 2 | đủ session, chờ review; không tự promote |
| LP-TEST | insufficient | 1 | 1 | 1 | 1 | 1 | sessions=1 < 2 |
| LP-COMMENT-VI | no_match | 0 | 0 | 0 | 0 | 0 | regex 0 hit |
| LP-COMMIT-VI | pending_review | 10 | 3 | 3 | 3 | 5 | đủ session, chờ review; không tự promote |
| LP-KHONG-NGAN | conflicting | 16 | 8 | 8 | 5 | 9 | xung đột cặp LP-NGAN/LP-KHONG-NGAN |
| LP-TOI-UU | no_match | 0 | 0 | 0 | 0 | 0 | regex 0 hit |

Classification counts: {"pending_review": 14, "conflicting": 2, "insufficient": 2}

Ngưỡng review: sessions >= 2. Không tự promote. Không hạ threshold.
Hit join: mirror loại theo independent=0; scope loại khi evidence_scope không thuộc global/project.
