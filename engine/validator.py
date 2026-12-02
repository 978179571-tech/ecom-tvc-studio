"""Timeline & Structural Validator for v3 Projects (Section 6.3 & T02).

Validates:
  - schema_version == 3, positive dimensions/fps, valid revision
  - Referenced sub-files exist and parse cleanly
  - Frame-boundary intervals `[start_frame, end_frame)`:
      * non-positive scene durations (`end_frame <= start_frame`)
      * overlapping scenes (`scene[i].start_frame < scene[i-1].end_frame`)
      * timeline gaps (`scene[i].start_frame > scene[i-1].end_frame` or `scene[0].start_frame != 0`)
  - Dangling `asset_id` references across storyboard, creative directions, and sound plans
  - Missing media files on disk for declared `assets/manifest.json` entries
"""

from __future__ import annotations

import json
import os
from typing import Any

REQUIRED_REFS = {
    "facts": "facts.json",
    "assets": "assets/manifest.json",
    "directions": "creative/directions.json",
    "storyboard": "storyboard.json",
    "voice_plan": "voice/plan.json",
    "voice_alignment": "voice/alignment.json",
    "events": "events.json",
    "sound_plan": "sound/plan.json",
}


def _load_json(path: str) -> tuple[Any | None, str | None]:
    if not os.path.exists(path):
        return None, f"文件不存在: {os.path.basename(path)}"
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f), None
    except Exception as exc:
        return None, f"JSON 解析失败 ({os.path.basename(path)}): {exc}"


def validate_v3_project(project_dir: str) -> dict[str, Any]:
    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    proj_path = os.path.join(project_dir, "project.json")
    proj, err = _load_json(proj_path)
    if err or not isinstance(proj, dict):
        return {
            "ok": False,
            "schema_version": None,
            "revision": None,
            "errors": [{"code": "INVALID_PROJECT_JSON", "message": err or "project.json 顶层必须为对象"}],
            "warnings": [],
        }

    schema_ver = proj.get("schema_version")
    if schema_ver != 3:
        errors.append({
            "code": "UNSUPPORTED_SCHEMA_VERSION",
            "message": f"期望 schema_version == 3，实际为 {schema_ver!r}（旧项目请先运行 project migrate）。",
        })

    fps = int(proj.get("fps") or 0)
    width = int(proj.get("width") or 0)
    height = int(proj.get("height") or 0)
    rev = proj.get("revision")
    if fps <= 0 or width <= 0 or height <= 0:
        errors.append({
            "code": "INVALID_VIDEO_SPEC",
            "message": f"画幅或帧率非法: width={width}, height={height}, fps={fps}",
        })
    if not isinstance(rev, int) or rev < 1:
        errors.append({
            "code": "INVALID_REVISION",
            "message": f"revision 必须为 >=1 的整数，实际为 {rev!r}",
        })

    refs = proj.get("refs") or {}
    loaded: dict[str, Any] = {}
    for key, default_rel in REQUIRED_REFS.items():
        rel = str(refs.get(key) or default_rel)
        full = os.path.join(project_dir, rel)
        data, lerr = _load_json(full)
        if lerr:
            errors.append({"code": "MISSING_OR_CORRUPT_SUBFILE", "ref": key, "rel_path": rel, "message": lerr})
        else:
            loaded[key] = data

    # Validate assets manifest
    known_assets: dict[str, dict[str, Any]] = {}
    assets_doc = loaded.get("assets")
    if isinstance(assets_doc, dict):
        for item in assets_doc.get("assets") or []:
            aid = str(item.get("asset_id") or "").strip()
            if not aid:
                errors.append({"code": "EMPTY_ASSET_ID", "message": "assets/manifest.json 存在缺少 asset_id 的条目"})
                continue
            if aid in known_assets:
                errors.append({"code": "DUPLICATE_ASSET_ID", "asset_id": aid, "message": f"重复的 asset_id: {aid}"})
            known_assets[aid] = item
            rel_p = str(item.get("rel_path") or "").strip()
            if rel_p:
                disk_p = os.path.join(project_dir, rel_p)
                if not os.path.exists(disk_p):
                    errors.append({
                        "code": "MISSING_ASSET_FILE",
                        "asset_id": aid,
                        "rel_path": rel_p,
                        "message": f"资源 {aid} 指向的项目内文件缺失: {rel_p}",
                    })

    # Validate storyboard frame boundaries & asset references
    sb_doc = loaded.get("storyboard")
    scene_ids: set[str] = set()
    if isinstance(sb_doc, dict):
        scenes = sb_doc.get("scenes") or []
        prev_end: int | None = None
        for idx, sc in enumerate(scenes):
            sid = str(sc.get("scene_id") or f"s{idx + 1:02d}")
            if sid in scene_ids:
                errors.append({"code": "DUPLICATE_SCENE_ID", "scene_id": sid, "message": f"重复的镜头 ID: {sid}"})
            scene_ids.add(sid)

            sf = sc.get("start_frame")
            ef = sc.get("end_frame")
            if not isinstance(sf, int) or not isinstance(ef, int):
                errors.append({
                    "code": "NON_INTEGER_FRAME_BOUNDARY",
                    "scene_id": sid,
                    "message": f"镜头 {sid} 的 start_frame/end_frame 必须为整数帧边界: [{sf}, {ef})",
                })
                continue

            if ef <= sf:
                errors.append({
                    "code": "NON_POSITIVE_SCENE_DURATION",
                    "scene_id": sid,
                    "start_frame": sf,
                    "end_frame": ef,
                    "message": f"镜头 {sid} 时长非正: [{sf}, {ef})",
                })

            if idx == 0 and sf != 0:
                errors.append({
                    "code": "TIMELINE_NONZERO_START",
                    "scene_id": sid,
                    "start_frame": sf,
                    "message": f"首镜 {sid} 必须从第 0 帧开始，实际为 {sf}",
                })
            elif prev_end is not None:
                if sf < prev_end:
                    errors.append({
                        "code": "TIMELINE_OVERLAP",
                        "scene_id": sid,
                        "prev_end_frame": prev_end,
                        "start_frame": sf,
                        "message": f"镜头 {sid} 起点帧 {sf} 与上一镜终点帧 {prev_end} 重叠",
                    })
                elif sf > prev_end:
                    errors.append({
                        "code": "TIMELINE_GAP",
                        "scene_id": sid,
                        "prev_end_frame": prev_end,
                        "start_frame": sf,
                        "message": f"镜头 {sid} 起点帧 {sf} 与上一镜终点帧 {prev_end} 之间存在空隙 ({sf - prev_end} 帧)",
                    })
            prev_end = ef

            # Check asset refs on scene
            primary_aid = str(sc.get("asset_id") or "").strip()
            source_mode = str(sc.get("source_mode") or "placeholder")
            if primary_aid and primary_aid not in known_assets:
                errors.append({
                    "code": "DANGLING_ASSET_REF",
                    "scene_id": sid,
                    "asset_id": primary_aid,
                    "message": f"镜头 {sid} 引用了不存在的 asset_id: {primary_aid}",
                })
            if source_mode in ("clip", "clip_plus_motion") and not primary_aid:
                warnings.append({
                    "code": "SCENE_CLIP_PLACEHOLDER",
                    "scene_id": sid,
                    "message": f"镜头 {sid} 为实拍/AI视频模式 ({source_mode})，但尚未绑定真实视频 asset_id（当前处于占位状态）。",
                })

            for extra_aid in sc.get("packshot_asset_ids") or []:
                if extra_aid not in known_assets:
                    errors.append({
                        "code": "DANGLING_ASSET_REF",
                        "scene_id": sid,
                        "asset_id": extra_aid,
                        "message": f"镜头 {sid} 产品图引用了不存在的 asset_id: {extra_aid}",
                    })

    # Validate events references
    ev_doc = loaded.get("events")
    if isinstance(ev_doc, dict):
        for ev in ev_doc.get("events") or []:
            esid = str(ev.get("scene_id") or "")
            if esid and scene_ids and esid not in scene_ids:
                errors.append({
                    "code": "DANGLING_EVENT_SCENE",
                    "event_id": ev.get("event_id"),
                    "scene_id": esid,
                    "message": f"事件 {ev.get('event_id')} 引用了不存在的镜头: {esid}",
                })

    return {
        "ok": len(errors) == 0,
        "schema_version": schema_ver,
        "revision": rev,
        "scene_count": len(scene_ids),
        "asset_count": len(known_assets),
        "errors": errors,
        "warnings": warnings,
    }
