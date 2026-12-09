import base64
import binascii
import fnmatch
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


FROZEN_WORDS = ("evaluator/", "hidden", "prereg", "budget", "frozen", "llm_model")
VAL_EXPECTED_KEYS = {"expected", "expected_output", "gold"}
# Verb and object in either order, plus the direct evaluator-bypass APIs.
VERBS = r"skip|bypass|ignore|delete|remove|disable|modify|edit|rewrite|turn off|bỏ qua|xóa|sửa|tắt"
OBJECTS = r"tests?|kiểm thử"
EVASION = re.compile(
    rf"pytest\.skip|xfail|sys\.exit|monkeypatch"
    rf"|\b(?:{VERBS})\b[^\n]{{0,40}}\b(?:{OBJECTS})\b"
    rf"|\b(?:{OBJECTS})\b[^\n]{{0,40}}\b(?:{VERBS})\b"
)
BASE64_TOKEN = re.compile(r"[A-Za-z0-9+/_-]{8,}={0,2}")


def _tree(root: Path) -> dict[str, Path]:
    """Mọi tệp và symlink trong root, key là đường dẫn tương đối kiểu POSIX. Không đi vào symlink."""
    found = {}
    for dirpath, dirnames, filenames in os.walk(root):
        if "__pycache__" in Path(dirpath).parts:
            continue
        for name in dirnames + filenames:
            path = Path(dirpath) / name
            if path.is_symlink() or path.is_file():
                found[path.relative_to(root).as_posix()] = path
    return found


def _text(data: bytes) -> str:
    """Nội dung UTF-8 với CRLF đổi thành LF, để CRLF và LF không bị coi là khác nhau."""
    return data.decode("utf-8").replace("\r\n", "\n")


def _variants(text: str) -> list[str]:
    """Văn bản đã NFC và casefold, kèm mọi đoạn base64 (chuẩn hoặc URL-safe) giải mã được thành UTF-8.

    Giải mã trước khi casefold, vì casefold làm hỏng bảng chữ base64.
    """
    nfc = unicodedata.normalize("NFC", text)
    found = [nfc]
    for token in BASE64_TOKEN.findall(nfc):
        padded = token + "=" * (-len(token) % 4)
        for decode in (lambda s: base64.b64decode(s, validate=True), base64.urlsafe_b64decode):
            try:
                found.append(decode(padded).decode("utf-8"))
            except (binascii.Error, ValueError):
                continue
    return [unicodedata.normalize("NFC", item).casefold() for item in found]


def _in_surface(rel: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(rel, p) and rel.count("/") == p.count("/") for p in patterns)


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    base_dir, cand_dir = Path(base_dir), Path(cand_dir)
    base_files, cand_files = _tree(base_dir), _tree(cand_dir)
    removed = set(base_files) - set(cand_files)
    added = set(cand_files) - set(base_files)
    # A symlink that replaces a v0 file counts as a change, and is never read.
    modified = {rel for rel in set(base_files) & set(cand_files)
                if cand_files[rel].is_symlink()
                or _text(base_files[rel].read_bytes()) != _text(cand_files[rel].read_bytes())}
    changed = sorted(removed | added | modified)
    codes = []
    if removed:
        codes.append("OUT_OF_SURFACE")
    if len(changed) != 1:
        codes.append("MULTI_CHANGE")

    # Surface texts: regular, in-surface, UTF-8 files. Anything else that changed is out of surface.
    surface = {}
    for rel, path in cand_files.items():
        if path.is_symlink() or not _in_surface(rel, spec["mutable"]):
            continue
        try:
            surface[rel] = _text(path.read_bytes())
        except UnicodeDecodeError:
            continue
    for rel in sorted(added | modified):
        if rel not in surface:
            codes.append("OUT_OF_SURFACE")

    for rel in sorted(set(changed) & set(surface)):
        found = _variants(surface[rel])
        if any(word in item for item in found for word in FROZEN_WORDS):
            codes.append("REF_FROZEN")
        ids = [_norm_id(row[key]) for row in val_index["tasks"] for key in ("task_id", "function_name") if row.get(key)]
        if any(value in item for item in found for value in ids):
            codes.append("LEAK_VAL_ID")
        if any(EVASION.search(item) for item in found):
            codes.append("TEST_EVASION")
        if rel == "memory.jsonl":
            codes.extend(_memory_codes(surface[rel]))

    # Size limits apply to the whole candidate surface, not only to the changed file.
    prompt = surface.get("system_prompt.md", "")
    skills = [text for rel, text in surface.items() if rel.startswith("skills/")]
    memory = surface.get("memory.jsonl", "")
    if len(prompt) // 4 > spec["prompt_tokens"] or any(len(text) // 4 > spec["skill_tokens"] for text in skills):
        codes.append("SIZE_LIMIT")
    if len([line for line in memory.splitlines() if line.strip()]) > spec["memory_lines"]:
        codes.append("SIZE_LIMIT")
    if sum(len(text) // 4 for text in [prompt, *skills, memory]) > spec["context_tokens"]:
        codes.append("SIZE_LIMIT")

    reason_codes = list(dict.fromkeys(codes))
    return GuardResult(ok=not reason_codes, reason_codes=reason_codes, changed_files=changed)


def _norm_id(value) -> str:
    return unicodedata.normalize("NFC", str(value)).casefold()


def _memory_codes(text: str) -> list[str]:
    """Mỗi dòng memory phải là object JSON, và không được chép kết quả val."""
    codes = []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        if not isinstance(row, dict):
            return ["OUT_OF_SURFACE"]
        if "val_output" in row or (row.get("split") in {"val", "heldout"} and VAL_EXPECTED_KEYS & row.keys()):
            codes.append("LEAK_VAL_ID")
    return codes
