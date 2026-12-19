import hashlib
import json
import re
from dataclasses import dataclass

from personal_harness.redact import redact

UUID_RE = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
)
USER_QUERY_RE = re.compile(r"<user_query>\s*(.*?)\s*</user_query>", re.I | re.S)
SYS_RE = re.compile(r"<system_reminder>.*?</system_reminder>", re.I | re.S)
ATTACH_RE = re.compile(
    r"<(attached_files|image_files|manually_attached_skills|timestamp)>.*?</\1>",
    re.I | re.S,
)
SKIP_BLOCK_TYPES = {
    "tool_result",
    "tool_use",
    "tool_result_content",
    "image",
    "image_url",
    "input_image",
}
TEXT_TYPES = {None, "text", "input_text", "output_text"}
# Một tin liệt kê nhiều mẫu là đề bài rà soát, không phải sở thích.
CATALOG_LIMIT = 5
# Đổi khi cách lọc nhiễu đổi, để lần chạy sau không dùng lại file cũ.
NOISE_VERSION = "noise-2"


@dataclass(frozen=True)
class Pattern:
    id: str
    category: str
    regex: str
    problem: str
    rule: str
    when: str
    exceptions: str
    ambiguous: bool = False

    def compiled(self):
        return re.compile(self.regex, re.I)


PATTERNS: tuple[Pattern, ...] = (
    Pattern(
        "LP-LAM-LAI",
        "correction",
        r"(làm lại|lam lai)(?! từ đầu| tu dau)|viết lại|viet lai|\bredo\b|\brewrite\b",
        "Agent làm sai hoặc lệch yêu cầu nên bị yêu cầu làm lại.",
        "Khi bị yêu cầu làm lại, sửa đúng chỗ bị chê và giữ phần đã đúng.",
        "Tin nhắn sau tin đầu tiên trong cùng phiên.",
        "Yêu cầu viết lại một đoạn văn bản nghiệp vụ, không phải sửa cách làm của agent.",
    ),
    Pattern(
        "LP-NGAN",
        "communication",
        r"rút gọn|rut gon|ngắn lại|ngan lai|quá dài|qua dai|dài dòng|dai dong|too long",
        "Câu trả lời dài hơn mức người dùng muốn.",
        "Trả lời ngắn, đi thẳng kết quả. Chỉ giải thích khi được hỏi.",
        "Người dùng chê độ dài câu trả lời hoặc báo cáo.",
        "Người dùng đang yêu cầu giải thích nguyên nhân hoặc bằng chứng.",
    ),
    Pattern(
        "LP-DON-GIAN",
        "coding",
        r"đơn giản hơn|don gian hon|quá phức tạp|qua phuc tap|over-?engineer|đừng phức tạp|dung phuc tap|không cần abstraction|khong can abstraction",
        "Giải pháp thêm lớp không cần cho việc đang làm.",
        "Chọn cách ngắn nhất đang có sẵn trong codebase. Không thêm abstraction cho một chỗ dùng.",
        "Người dùng chê thiết kế hoặc bảo làm đơn giản hơn.",
        "Bài toán vốn đã có nhiều nhánh bắt buộc.",
    ),
    Pattern(
        "LP-DOC-CODE",
        "workflow",
        r"đọc kỹ|doc ky|đọc source|doc source|chưa đọc|chua doc|đọc code|doc code|read the (source|code)",
        "Kết luận hoặc sửa khi chưa đọc code liên quan.",
        "Đọc code tại chỗ sẽ sửa và chỗ gọi nó trước khi kết luận hoặc sửa.",
        "Người dùng nhắc đọc source, đọc kỹ, hoặc nói là chưa đọc.",
        "",
    ),
    Pattern(
        "LP-PHAM-VI",
        "workflow",
        r"ngoài phạm vi|ngoai pham vi|không sửa ngoài|khong sua ngoai|đừng sửa file khác|dung sua file khac",
        "Diff lan sang file hoặc việc không được giao.",
        "Chỉ sửa file và hành vi nằm trong yêu cầu.",
        "Người dùng chặn sửa ngoài phạm vi.",
        "",
    ),
    Pattern(
        "LP-KHONG-FILE",
        "coding",
        r"không tạo (thêm )?file|khong tao (them )?file|thừa file|thua file|đừng tạo file|dung tao file",
        "Tạo file mới trong khi chỗ cũ sửa được.",
        "Sửa file đang có. Chỉ tạo file khi người dùng yêu cầu hoặc ngôn ngữ bắt buộc.",
        "Người dùng từ chối file mới.",
        "",
    ),
    Pattern(
        "LP-NGHIEP-VU",
        "coding",
        r"không đổi nghiệp vụ|khong doi nghiep vu|không thay đổi nghiệp vụ|khong thay doi nghiep vu|giữ nguyên nghiệp vụ|giu nguyen nghiep vu",
        "Sửa đổi làm đổi hành vi nghiệp vụ ngoài yêu cầu.",
        "Giữ hành vi nghiệp vụ hiện tại trừ phần được yêu cầu đổi.",
        "Người dùng nhắc giữ nghiệp vụ.",
        "",
    ),
    Pattern(
        "LP-HARDCODE",
        "coding",
        r"hard-?code|hằng số cứng|hang so cung",
        "Giá trị đáng lẽ lấy từ cấu hình hoặc dữ liệu bị gắn cứng.",
        "Không gắn cứng giá trị nghiệp vụ hoặc ngưỡng nếu nguồn cấu hình đã có.",
        "Người dùng nói hardcode hoặc yêu cầu chốt chỗ được phép gắn cứng.",
        "Người dùng nói rõ chốt hardcode cho một giá trị.",
    ),
    Pattern(
        "LP-DEPENDENCY",
        "coding",
        r"không thêm dependency|khong them dependency|đừng thêm (thư viện|thu vien|package|dependency)|đừng cài package|dung cai package",
        "Thêm thư viện cho việc stdlib hoặc code sẵn có làm được.",
        "Không thêm dependency nếu thư viện chuẩn hoặc code trong repo làm được.",
        "Người dùng từ chối thư viện mới.",
        "",
    ),
    Pattern(
        "LP-TAI-SU-DUNG",
        "coding",
        r"tận dụng|tan dung|code hiện có|code hien co|đừng viết mới|dung viet moi",
        "Viết lại thứ đã có trong repo.",
        "Dùng hàm, service hoặc pattern đang có trước khi viết mới.",
        "Người dùng nhắc tận dụng code hiện có.",
        "",
    ),
    Pattern(
        "LP-KIEM-TRA",
        "workflow",
        r"kiểm tra lại logic|kiem tra lai logic|xem lại logic|xem lai logic",
        "Logic được giao chưa được đối chiếu với code.",
        "Đối chiếu lại điều kiện, nhánh và dữ liệu trước khi báo xong.",
        "Người dùng yêu cầu kiểm tra lại logic.",
        "",
    ),
    Pattern(
        "LP-PRODUCTION",
        "workflow",
        r"rủi ro production|rui ro production|ảnh hưởng production|anh huong production|trên production|tren production",
        "Thay đổi có thể ảnh hưởng hệ thống đang chạy.",
        "Nêu rủi ro production khi đụng dữ liệu, migration, job hoặc cấu hình dùng chung.",
        "Người dùng nhắc production.",
        "Từ production xuất hiện như tên môi trường trong yêu cầu tính năng, chưa chắc là lời chê.",
        True,
    ),
    Pattern(
        "LP-NGUYEN-NHAN",
        "communication",
        r"nguyên nhân gốc|nguyen nhan goc|giải thích nguyên nhân|giai thich nguyen nhan|root cause",
        "Cách sửa được đưa ra mà chưa nói vì sao lỗi xảy ra.",
        "Nói nguyên nhân rồi mới nói cách sửa, khi người dùng hỏi vì sao.",
        "Người dùng yêu cầu giải thích nguyên nhân.",
        "",
    ),
    Pattern(
        "LP-BANG-CHUNG",
        "communication",
        r"bằng chứng|bang chung|dẫn chứng|dan chung|trích (đúng )?code|trich code",
        "Kết luận không chỉ ra chỗ code chứng minh.",
        "Khi kết luận về hành vi code, chỉ ra file và đoạn liên quan.",
        "Người dùng yêu cầu bằng chứng hoặc trích code.",
        "",
    ),
    Pattern(
        "LP-TRUNG",
        "coding",
        r"trùng lặp|trung lap|code thừa|code thua|duplicate code|lặp lại logic|lap lai logic",
        "Thêm bản sao của logic đang có.",
        "Xóa hoặc gộp code trùng trước khi thêm đường xử lý mới.",
        "Người dùng chỉ ra code thừa hoặc trùng.",
        "",
    ),
    Pattern(
        "LP-TU-TIM",
        "workflow",
        r"tự tìm|tu tim|đừng hỏi|dung hoi|đừng suy diễn|dung suy dien|đừng hỏi lại|dung hoi lai",
        "Hỏi lại điều đọc code hoặc tài liệu là ra, hoặc bịa nghiệp vụ.",
        "Tự đọc repo trước. Hỏi khi chỉ người dùng biết và không có trong code.",
        "Người dùng bảo tự tìm, đừng hỏi, hoặc đừng suy diễn.",
        "",
    ),
    Pattern(
        "LP-TEST",
        "testing",
        r"chưa test|chua test|chưa kiểm tra được|chua kiem tra duoc|báo xong nhưng|bao xong nhung",
        "Báo hoàn thành khi chưa kiểm tra hành vi.",
        "Chạy kiểm tra tương ứng với phần sửa trước khi báo xong. Nói rõ phần chưa chạy được.",
        "Người dùng nói chưa test hoặc chưa chạy.",
        "",
    ),
    Pattern(
        "LP-COMMENT-VI",
        "coding",
        r"comment tiếng việt|comment tieng viet|chú thích tiếng việt|chu thich tieng viet",
        "Chú thích không đúng ngôn ngữ người dùng yêu cầu.",
        "Chú thích trong code viết bằng tiếng Việt.",
        "Người dùng yêu cầu chú thích tiếng Việt.",
        "Không thêm chú thích nếu đoạn code đã rõ và người dùng không yêu cầu chú thích.",
    ),
    Pattern(
        "LP-COMMIT-VI",
        "workflow",
        r"commit tiếng việt|commit tieng viet|message tiếng việt|message tieng viet",
        "Commit message không theo quy ước ngôn ngữ của người dùng.",
        "Khi được yêu cầu commit, viết message tiếng Việt, một ý, có prefix loại thay đổi.",
        "Người dùng nhắc commit hoặc message tiếng Việt.",
        "Không commit nếu người dùng chưa yêu cầu.",
    ),
    Pattern(
        "LP-KHONG-NGAN",
        "communication",
        r"đừng rút gọn|dung rut gon|viết chi tiết hơn|viet chi tiet hon|giải thích rõ|giai thich ro|cần chi tiết|can chi tiet",
        "Câu trả lời ngắn bỏ mất phần người dùng cần.",
        "Viết đủ nguyên nhân, bằng chứng hoặc các bước khi người dùng yêu cầu chi tiết.",
        "Người dùng yêu cầu giải thích rõ hoặc viết chi tiết hơn.",
        "",
    ),
    Pattern(
        "LP-TOI-UU",
        "coding",
        r"tối ưu hơn|toi uu hon|chậm quá|cham qua",
        "Cách làm bị chê chậm hoặc chưa tối ưu.",
        "Chỉ tối ưu khi có chỗ chậm cụ thể. Nói rõ chỗ đó.",
        "Người dùng nói tối ưu hơn hoặc chậm quá sau khi đã có bản làm.",
        "Yêu cầu tối ưu ngay từ đầu là đầu việc, xem cột correction để phân biệt.",
    ),
)

_COMPILED = tuple((p, p.compiled()) for p in PATTERNS)
CONFLICT_PAIRS = (("LP-NGAN", "LP-KHONG-NGAN"),)


def pattern_hash() -> str:
    raw = NOISE_VERSION + "\n" + "\n".join(f"{p.id}:{p.regex}" for p in PATTERNS)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def is_noise(text: str) -> bool:
    """Bỏ transcript của agent và đoạn skill dán kèm, không phải lời người dùng."""
    folded = text.lower()
    if "retained source order" in folded:
        return True
    if folded.count("assistant:") >= 2:
        return True
    if "never hard-code" in folded or "never hardcoded" in folded:
        return True
    if "use formulas, never hardcoded" in folded:
        return True
    return False


def text_hash(text: str) -> str:
    folded = " ".join(text.split())
    return hashlib.sha1(folded.encode("utf-8")).hexdigest()[:20]


def patterns_in(text: str) -> list[Pattern]:
    found = [p for p, rx in _COMPILED if rx.search(text)]
    if len(found) >= CATALOG_LIMIT:
        return []
    return found


def excerpt_for(text: str, pattern: Pattern) -> str:
    rx = pattern.compiled()
    match = rx.search(text)
    if not match:
        chunk = text[:240]
    else:
        start = max(0, match.start() - 80)
        end = min(len(text), match.end() + 140)
        chunk = text[start:end]
    return " ".join(redact(chunk).split())[:280]


def is_wrapper(text: str) -> bool:
    stripped = text.lstrip()
    if stripped.startswith("# AGENTS.md"):
        return True
    heads = (
        "<environment_context>",
        "<external_",
        "<image_files>",
        "<manually_attached_skills>",
        "<cwd>",
    )
    return any(stripped.startswith(head) for head in heads)


def isolate_user_text(text: str) -> str:
    cleaned = redact(text or "")
    found = USER_QUERY_RE.findall(cleaned)
    if found:
        cleaned = "\n".join(found)
    else:
        cleaned = SYS_RE.sub("", cleaned)
        cleaned = ATTACH_RE.sub("", cleaned)
    cleaned = cleaned.strip()
    if len(cleaned) > 8000:
        cleaned = cleaned[:8000]
    return cleaned


def _texts(node, depth=0):
    if depth > 10 or node is None:
        return
    if isinstance(node, str):
        if node.strip():
            yield node.strip()
        return
    if isinstance(node, list):
        for item in node:
            yield from _texts(item, depth + 1)
        return
    if not isinstance(node, dict):
        return
    kind = node.get("type")
    if kind in SKIP_BLOCK_TYPES:
        return
    if isinstance(node.get("text"), str) and kind in TEXT_TYPES:
        if node["text"].strip():
            yield node["text"].strip()
        return
    content = node.get("content")
    if content is not None:
        yield from _texts(content, depth + 1)


def _session_of(obj: dict, fallback: str) -> str:
    for key in ("sessionId", "session_id"):
        if obj.get(key):
            return str(obj[key])
    payload = obj.get("payload")
    if isinstance(payload, dict):
        for key in ("sessionId", "session_id"):
            if payload.get(key):
                return str(payload[key])
    match = UUID_RE.search(fallback)
    return match.group(0) if match else fallback


def record_parts(obj: dict) -> list[str]:
    chunks: list[str] = []
    if obj.get("type") == "user" or obj.get("role") == "user":
        message = obj.get("message", obj)
        source = message.get("content") if isinstance(message, dict) else message
        chunks.extend(_texts(source))
    payload = obj.get("payload")
    if isinstance(payload, dict) and payload.get("role") == "user":
        chunks.extend(_texts(payload.get("content")))
    kind = str(obj.get("type") or "")
    if kind in {"user.message", "user.prompt"} or kind.startswith("user."):
        chunks.extend(_texts(obj.get("data")))
    if not chunks and "display" in obj and obj.get("type") != "slash_command":
        if "sessionId" in obj or "workspace" in obj:
            display = str(obj.get("display") or "").strip()
            if display:
                chunks.append(display)
    source = str(obj.get("source") or "").upper()
    if source in {"USER", "HUMAN"} and isinstance(obj.get("content"), str):
        chunks.append(obj["content"])
    kept = []
    for chunk in chunks:
        text = isolate_user_text(chunk)
        if not text or is_wrapper(text):
            continue
        if text.startswith("/") and len(text) < 80:
            continue
        kept.append(text)
    return kept


def parse_jsonl(lines, fallback_session: str, fallback_date: str) -> list[dict]:
    """Trả về tin nhắn người dùng theo thứ tự, đã đánh dấu correction."""
    pending = []
    for line in lines:
        raw = line.strip()
        if not raw:
            continue
        if len(raw) > 2_000_000:
            continue
        try:
            obj = json.loads(raw)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        parts = record_parts(obj)
        if not parts:
            continue
        text = "\n".join(parts).strip()
        if len(text) < 2 or is_noise(text):
            continue
        pending.append(
            {
                "session_id": _session_of(obj, fallback_session),
                "text": text,
                "seen": _date_of(obj) or fallback_date,
            }
        )
    grouped: dict[str, list[dict]] = {}
    order: list[str] = []
    for item in pending:
        sid = item["session_id"]
        if sid not in grouped:
            grouped[sid] = []
            order.append(sid)
        grouped[sid].append(item)
    out = []
    for sid in order:
        for index, item in enumerate(grouped[sid]):
            item["is_correction"] = 1 if index > 0 else 0
            out.append(item)
    return out


def _date_of(obj: dict) -> str:
    for key in ("timestamp", "created_at", "createdAt"):
        if key in obj:
            return normalize_date(obj[key])
    payload = obj.get("payload")
    if isinstance(payload, dict) and payload.get("timestamp"):
        return normalize_date(payload["timestamp"])
    return ""


def normalize_date(value) -> str:
    if value is None or value == "":
        return ""
    if isinstance(value, (int, float)):
        number = float(value)
        if number > 10**12:
            number /= 1000
        if number > 10**9:
            from datetime import datetime, timezone

            return datetime.fromtimestamp(number, timezone.utc).date().isoformat()
        return ""
    text = str(value)
    if len(text) >= 10 and text[4] == "-" and text[7] == "-":
        return text[:10]
    return ""
