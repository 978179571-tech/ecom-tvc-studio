"""Atomic Transactional Project Store & Undo Engine for v3 Projects (Section 6.2 & 6.5).

Key guarantees:
  1. `base_revision` optimistic concurrency check before any write (`RevisionConflictError`).
  2. Pre-write validation & atomic temp-file swap (`os.replace`) — never leaves half-written JSON.
  3. Full snapshot saved before every mutation (`history/snapshots/rev_<NNNN>.json`) +
     append-only audit log (`history/transactions.jsonl`) recording intent, changed files,
     affected scenes, and invalidated cache scopes.
  4. `undo_project(project_id, base_revision=...)` restores the exact prior configuration &
     asset references without deleting raw media or cached voice files on disk.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import os
import re
from typing import Any

from engine.validator import REQUIRED_REFS, validate_v3_project

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECTS_ROOT = os.path.join(REPO_ROOT, "projects")


class RevisionConflictError(RuntimeError):
    def __init__(self, expected: int, actual: int):
        super().__init__(f"版本冲突: 请求基于 revision={expected}，但当前磁盘版本为 revision={actual}")
        self.expected = expected
        self.actual = actual


class ProjectValidationError(RuntimeError):
    def __init__(self, report: dict[str, Any]):
        super().__init__(f"项目配置校验未通过: {report.get('errors')}")
        self.report = report


def safe_project_id(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(raw or "").strip()).strip("_")
    if not cleaned:
        raise ValueError("非法的 project_id")
    return cleaned


def get_project_dir(project_id: str, root: str | None = None) -> str:
    return os.path.join(root or PROJECTS_ROOT, safe_project_id(project_id))


def is_v3_project(project_dir: str) -> bool:
    pj = os.path.join(project_dir, "project.json")
    if not os.path.exists(pj):
        return False
    try:
        with open(pj, "r", encoding="utf-8") as f:
            return json.load(f).get("schema_version") == 3
    except Exception:
        return False


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")


def write_json_atomic(path: str, data: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    serialized = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    # Verify round-trip parse before touching disk
    json.loads(serialized)
    tmp_path = f"{path}.tmp.{os.getpid()}"
    with open(tmp_path, "w", encoding="utf-8") as f:
        f.write(serialized)
    os.replace(tmp_path, path)


def read_json(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def init_v3_project(
    *,
    project_id: str,
    project_name: str,
    category: str = "medical_device",
    aspect_ratio: str = "9:16",
    width: int = 1080,
    height: int = 1920,
    fps: int = 24,
    target_duration_sec: float = 35.0,
    projects_root: str | None = None,
    overwrite: bool = False,
) -> dict[str, Any]:
    pid = safe_project_id(project_id)
    pdir = get_project_dir(pid, root=projects_root)
    if os.path.exists(os.path.join(pdir, "project.json")) and not overwrite:
        raise FileExistsError(f"项目已存在: {pid}")

    for sub in ("assets", "creative", "voice", "sound", "reviews", "history/snapshots", "out"):
        os.makedirs(os.path.join(pdir, sub), exist_ok=True)

    now = _now_iso()
    project_doc = {
        "schema_version": 3,
        "project_id": pid,
        "project_name": project_name,
        "category": category,
        "aspect_ratio": aspect_ratio,
        "width": int(width),
        "height": int(height),
        "fps": int(fps),
        "target_duration_sec": float(target_duration_sec),
        "render_engine": "remotion",
        "selected_direction_id": "",
        "selected_voice_id": "",
        "revision": 1,
        "created_at": now,
        "updated_at": now,
        "refs": dict(REQUIRED_REFS),
    }
    sub_docs = {
        "facts": {
            "schema_version": 3,
            "confirmed_facts": {},
            "candidate_facts": [],
            "sources": [],
            "missing_items": [],
        },
        "assets": {
            "schema_version": 3,
            "assets": [],
        },
        "directions": {
            "schema_version": 3,
            "script_draft": [],
            "directions": [],
            "selected_direction_id": "",
            "emil_reviews": [],
        },
        "storyboard": {
            "schema_version": 3,
            "fps": int(fps),
            "total_frames": 0,
            "scenes": [],
        },
        "voice_plan": {
            "schema_version": 3,
            "provider": "edge-tts",
            "voice_id": "",
            "rate": "+0%",
            "breath_gap_sec": 0.32,
            "pronunciation_overrides": {},
            "auditions": [],
            "sentences": [],
        },
        "voice_alignment": {
            "schema_version": 3,
            "source": "",
            "confidence": 1.0,
            "sentences": [],
        },
        "events": {
            "schema_version": 3,
            "events": [],
        },
        "sound_plan": {
            "schema_version": 3,
            "enable_bgm": False,
            "enable_sfx": False,
            "bgm": {},
            "sfx_events": [],
            "ducking_db": -9.0,
        },
    }

    write_json_atomic(os.path.join(pdir, "project.json"), project_doc)
    for ref_key, rel_path in REQUIRED_REFS.items():
        write_json_atomic(os.path.join(pdir, rel_path), sub_docs[ref_key])

    val = validate_v3_project(pdir)
    if not val["ok"]:
        raise ProjectValidationError(val)

    _save_snapshot(pdir, 1)
    _append_tx_log(
        pdir,
        {
            "revision": 1,
            "prev_revision": 0,
            "timestamp": now,
            "actor": "agent_cli",
            "intent": f"Initialize v3 project '{project_name}'",
            "changed_files": ["project.json", *REQUIRED_REFS.values()],
            "affected_scenes": [],
            "invalidated_scopes": ["all"],
        },
    )
    return {"project_dir": pdir, "project": project_doc, "validation": val}


def load_v3_bundle(project_id: str, projects_root: str | None = None) -> dict[str, Any]:
    pdir = get_project_dir(project_id, root=projects_root)
    proj = read_json(os.path.join(pdir, "project.json"))
    refs = proj.get("refs") or REQUIRED_REFS
    bundle: dict[str, Any] = {"project_dir": pdir, "project": proj}
    for key, default_rel in REQUIRED_REFS.items():
        rel = refs.get(key, default_rel)
        bundle[key] = read_json(os.path.join(pdir, rel))
    return bundle


def _capture_state_dict(pdir: str) -> dict[str, Any]:
    proj = read_json(os.path.join(pdir, "project.json"))
    refs = proj.get("refs") or REQUIRED_REFS
    files: dict[str, Any] = {"project.json": proj}
    for _, default_rel in REQUIRED_REFS.items():
        rel = next((refs[k] for k, d in REQUIRED_REFS.items() if d == default_rel and k in refs), default_rel)
        files[rel] = read_json(os.path.join(pdir, rel))
    return files


def _save_snapshot(pdir: str, rev: int) -> str:
    snap_path = os.path.join(pdir, "history", "snapshots", f"rev_{rev:04d}.json")
    write_json_atomic(snap_path, _capture_state_dict(pdir))
    return snap_path


def _append_tx_log(pdir: str, entry: dict[str, Any]) -> None:
    tx_path = os.path.join(pdir, "history", "transactions.jsonl")
    os.makedirs(os.path.dirname(tx_path), exist_ok=True)
    with open(tx_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _infer_invalidated_scopes(changed_keys: list[str]) -> list[str]:
    scopes: set[str] = set()
    for k in changed_keys:
        if k in ("directions", "project"):
            scopes.update(["global_style", "visual"])
        elif k == "storyboard":
            scopes.update(["visual", "events"])
        elif k in ("voice_plan", "voice_alignment"):
            scopes.update(["voice", "alignment", "events", "sound"])
        elif k == "events":
            scopes.update(["visual", "sound"])
        elif k == "sound_plan":
            scopes.add("sound")
        elif k == "assets":
            scopes.add("assets")
    return sorted(scopes)


def commit_v3_transaction(
    project_id: str,
    *,
    intent: str,
    updates: dict[str, Any],
    base_revision: int | None = None,
    actor: str = "agent_cli",
    affected_scenes: list[str] | None = None,
    affected_outputs: list[str] | None = None,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Atomically apply updates to one or more bundle documents (`project`, `facts`, `assets`, `storyboard`, etc.)."""
    pdir = get_project_dir(project_id, root=projects_root)
    current = load_v3_bundle(project_id, projects_root=projects_root)
    cur_rev = int(current["project"]["revision"])

    if base_revision is not None and int(base_revision) != cur_rev:
        raise RevisionConflictError(expected=int(base_revision), actual=cur_rev)

    # Ensure current rev snapshot exists before mutating
    cur_snap = os.path.join(pdir, "history", "snapshots", f"rev_{cur_rev:04d}.json")
    if not os.path.exists(cur_snap):
        _save_snapshot(pdir, cur_rev)

    next_rev = cur_rev + 1
    now = _now_iso()

    # Stage in memory and validate via temp copy or rollback on failure
    backup_state = _capture_state_dict(pdir)
    changed_files: list[str] = ["project.json"]
    changed_keys: list[str] = []

    new_proj = copy.deepcopy(current["project"])
    if "project" in updates and isinstance(updates["project"], dict):
        for pk, pv in updates["project"].items():
            if pk not in ("schema_version", "project_id", "revision"):
                new_proj[pk] = pv
        changed_keys.append("project")
    new_proj["revision"] = next_rev
    new_proj["updated_at"] = now

    refs = new_proj.get("refs") or REQUIRED_REFS
    try:
        write_json_atomic(os.path.join(pdir, "project.json"), new_proj)
        for key, val in updates.items():
            if key == "project":
                continue
            if key not in REQUIRED_REFS:
                raise ValueError(f"未知的项目子文档键: {key}")
            rel = refs.get(key, REQUIRED_REFS[key])
            write_json_atomic(os.path.join(pdir, rel), val)
            changed_files.append(rel)
            changed_keys.append(key)

        val_report = validate_v3_project(pdir)
        if not val_report["ok"]:
            raise ProjectValidationError(val_report)
    except Exception:
        # Atomic rollback to exact pre-transaction state
        for rel, content in backup_state.items():
            write_json_atomic(os.path.join(pdir, rel), content)
        raise

    _save_snapshot(pdir, next_rev)
    scopes = _infer_invalidated_scopes(changed_keys)
    tx_entry = {
        "revision": next_rev,
        "prev_revision": cur_rev,
        "timestamp": now,
        "actor": actor,
        "intent": intent,
        "changed_files": changed_files,
        "affected_scenes": list(affected_scenes or []),
        "affected_outputs": list(affected_outputs or []),
        "invalidated_scopes": scopes,
    }
    _append_tx_log(pdir, tx_entry)
    return {
        "project_id": new_proj["project_id"],
        "prev_revision": cur_rev,
        "revision": next_rev,
        "transaction": tx_entry,
        "validation": val_report,
    }


def undo_v3_project(
    project_id: str,
    *,
    base_revision: int | None = None,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Undo the most recent change by restoring the previous revision's state & asset refs."""
    pdir = get_project_dir(project_id, root=projects_root)
    proj = read_json(os.path.join(pdir, "project.json"))
    cur_rev = int(proj["revision"])

    if base_revision is not None and int(base_revision) != cur_rev:
        raise RevisionConflictError(expected=int(base_revision), actual=cur_rev)

    if cur_rev <= 1:
        raise ValueError("当前已是初始版本 (revision=1)，无可撤销的历史记录。")

    # Walk transaction log to support multiple consecutive undos cleanly
    tx_path = os.path.join(pdir, "history", "transactions.jsonl")
    target_snap_rev = cur_rev - 1
    if os.path.exists(tx_path):
        with open(tx_path, encoding="utf-8") as f_tx:
            txs = [json.loads(line) for line in f_tx if line.strip()]
        # Find the state prior to the latest non-undone mutation
        if txs and txs[-1].get("restored_from_revision"):
            target_snap_rev = max(1, int(txs[-1]["restored_from_revision"]) - 1)
        elif txs:
            target_snap_rev = int(txs[-1].get("prev_revision") or (cur_rev - 1))

    snap_path = os.path.join(pdir, "history", "snapshots", f"rev_{target_snap_rev:04d}.json")
    if not os.path.exists(snap_path):
        raise FileNotFoundError(f"找不到历史快照: rev_{target_snap_rev:04d}.json")

    snap_files: dict[str, Any] = read_json(snap_path)
    next_rev = cur_rev + 1
    now = _now_iso()

    restored_proj = copy.deepcopy(snap_files["project.json"])
    restored_proj["revision"] = next_rev
    restored_proj["updated_at"] = now

    changed_files: list[str] = []
    for rel, content in snap_files.items():
        if rel == "project.json":
            write_json_atomic(os.path.join(pdir, rel), restored_proj)
        else:
            write_json_atomic(os.path.join(pdir, rel), content)
        changed_files.append(rel)

    val_report = validate_v3_project(pdir)
    _save_snapshot(pdir, next_rev)
    tx_entry = {
        "revision": next_rev,
        "prev_revision": cur_rev,
        "restored_from_revision": target_snap_rev,
        "timestamp": now,
        "actor": "agent_cli",
        "intent": f"Undo revision {cur_rev} -> restore state of revision {target_snap_rev}",
        "changed_files": changed_files,
        "affected_scenes": ["all"],
        "invalidated_scopes": ["visual", "voice", "sound", "events"],
    }
    _append_tx_log(pdir, tx_entry)
    return {
        "project_id": restored_proj["project_id"],
        "undone_revision": cur_rev,
        "restored_state_revision": target_snap_rev,
        "revision": next_rev,
        "transaction": tx_entry,
        "validation": val_report,
    }
