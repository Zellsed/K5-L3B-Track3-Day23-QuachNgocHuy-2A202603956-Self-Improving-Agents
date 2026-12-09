import shutil
import tempfile
from pathlib import Path

# Giữ nguyên tên smoke ở mức module: test thay hàm này bằng bản giả.
# Cho sẵn thêm: harness.registry_ops.snapshot(registry_dir, version) kiểm schema
# state, checksum memory và manifest <version>.sha256.json; harness.contracts có
# file_hash, tree_hash, write_json, atomic_text; tools.lock có verify.
from harness.contracts import atomic_text, file_hash, read_json, tree_hash, write_json
from harness.registry_ops import ReleaseBlocked, smoke, smoke_label, snapshot
from tools import lock as candidate_lock


def _smoke_passed(result: dict) -> bool:
    return result.get("passed") == 3 and result.get("total") == 3


def release(version: str, gate_report: Path, lock: Path, approve: bool) -> dict:
    """Nhận phiên bản v1, đường dẫn biên bản gate, lock và phê duyệt tường minh.

    lock là <workspace>/results/lock.json, vì vậy workspace = lock.parent.parent
    và registry = workspace/"versions". Trình tự:

    1. Chặn khi approve khác True hoặc version khác "v1".
    2. tools.lock.verify(workspace, lock) xác minh ứng viên và PREREG còn khớp.
    3. Biên bản gate phải ACCEPT, exit_code 0, lock_hash bằng file_hash(lock),
       cand_hash và prereg_hash khớp lock.
    4. Chép candidates/<tên trong lock> sang thư mục tạm, ghi lại
       state.json.memory_sha256 = file_hash(memory.jsonl).
    5. smoke(thư mục tạm, workspace) trả {"passed": 3, "total": 3} mới đi tiếp.
    6. Tạo versions/v1 (đã có mà tree_hash khác thì chặn), ghi
       versions/v1.sha256.json = {"snapshot_hash": ...}, rồi atomic_text ACTIVE.

    Trả {"active": "v1", "smoke": "3/3", "snapshot_hash": ...}; smoke là chuỗi
    do smoke_label tạo. Mọi điều kiện không đạt ném ReleaseBlocked và giữ
    ACTIVE. Ví dụ smoke 2/3 chặn phát hành v1.

    Xem docs/GUIDE.md § CP5, docs/CONTRACTS.md § Registry.
    """
    if approve is not True or version != "v1":
        raise ReleaseBlocked("Cần phê duyệt tường minh và phiên bản v1")
    workspace = lock.parent.parent
    registry = workspace / "versions"
    try:
        locked = candidate_lock.verify(workspace, lock)
        report = read_json(gate_report)
    except (OSError, ValueError, KeyError) as exc:
        raise ReleaseBlocked("Khóa hoặc biên bản gate không đọc được hoặc đã đổi") from exc
    if (report.get("decision") != "ACCEPT" or report.get("exit_code") != 0
            or report.get("lock_hash") != file_hash(lock) or report.get("cand_hash") != locked["cand_hash"]
            or report.get("prereg_hash") != locked["prereg_hash"]):
        raise ReleaseBlocked("Biên bản gate không phải ACCEPT khớp với khóa")

    with tempfile.TemporaryDirectory() as tmp:
        draft = Path(tmp) / "v1"
        shutil.copytree(workspace / "candidates" / locked["candidate"], draft)
        state = read_json(draft / "state.json")
        state["memory_sha256"] = file_hash(draft / "memory.jsonl")
        write_json(draft / "state.json", state)
        result = smoke(draft, workspace)
        if not _smoke_passed(result):
            raise ReleaseBlocked(f"Smoke {smoke_label(result)} chưa đạt 3/3, không phát hành")
        target = registry / "v1"
        if target.exists():
            if tree_hash(target) != tree_hash(draft):
                raise ReleaseBlocked("versions/v1 đã có nội dung khác với ứng viên đã khóa")
        else:
            shutil.copytree(draft, target)

    manifest = {"snapshot_hash": tree_hash(target)}
    write_json(registry / "v1.sha256.json", manifest)
    snapshot(registry, "v1")
    atomic_text(registry / "ACTIVE", "v1\n")
    return {"active": "v1", "smoke": smoke_label(result), "snapshot_hash": manifest["snapshot_hash"]}


def rollback(to: str, registry_dir: Path) -> dict:
    """Nhận phiên bản đích và thư mục registry, trả biên bản khôi phục.

    snapshot(registry_dir, to) kiểm snapshot và state trước, sau đó
    smoke(đường dẫn snapshot) phải đạt, cuối cùng mới đổi ACTIVE nguyên tử bằng
    atomic_text. registry_dir có thể là bản nháp ngoài versions/, smoke mặc
    định lấy tác vụ từ workspace của lab. Trả active, smoke (chuỗi "3/3"),
    state_restored, state_sha256 (file_hash của state.json), memory_sha256
    (giá trị trong state). Nếu ACTIVE đã đúng đích, không ghi lại con trỏ và
    trả cùng biên bản. Snapshot thiếu, lỗi schema hoặc smoke trượt gây
    ReleaseBlocked. Ví dụ v1 về v0 cho active="v0", state_restored=True.

    Xem docs/GUIDE.md § CP5, docs/CONTRACTS.md § Registry.
    """
    registry_dir = Path(registry_dir)
    path, state = snapshot(registry_dir, to)
    result = smoke(path)
    if not _smoke_passed(result):
        raise ReleaseBlocked(f"Smoke {smoke_label(result)} của {to} chưa đạt 3/3, giữ ACTIVE cũ")
    outcome = {"active": to, "smoke": smoke_label(result), "state_restored": True,
               "state_sha256": file_hash(path / "state.json"), "memory_sha256": state["memory_sha256"]}
    pointer = registry_dir / "ACTIVE"
    if not pointer.is_file() or pointer.read_text(encoding="utf-8").strip() != to:
        atomic_text(pointer, to + "\n")
    return outcome
