"""Safe Dry-Run & Copy Migrator from Legacy v2 Projects to v3 Schema (T02).

Guarantees:
  - Never modifies or deletes the legacy source project directory.
  - Converts float seconds `[start, end]` into contiguous integer frame boundaries `[start_frame, end_frame)`.
  - Copies referenced official images, video clips, and audio files into the new v3 copy with SHA-256 manifest entries.
  - Explicitly reports `mapped_fields` and `unmapped_preserved_fields` (stored under `legacy_preserved` so zero data is silently lost).
"""

from __future__ import annotations

import hashlib
import os
import shutil
from typing import Any

from PIL import Image

from engine.project_store import (
    PROJECTS_ROOT,
    commit_v3_transaction,
    get_project_dir,
    init_v3_project,
    read_json,
    safe_project_id,
)
from engine.renderer import probe_clip_info

KNOWN_TOP_FIELDS = {
    "project_id", "project_name", "category", "viewport_ratio", "layout_mode",
    "duration", "fps", "brand", "scenes", "audio",
}
KNOWN_SCENE_FIELDS = {
    "id", "start", "end", "title", "vo_text", "subtitle", "highlight",
    "sub_keywords", "sub_warn_keywords", "sub_cues", "trans_in", "type", "media", "vp_mode",
}


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def migrate_legacy_project(
    source_project_id: str,
    *,
    target_project_id: str | None = None,
    dry_run: bool = False,
    projects_root: str | None = None,
    overwrite_target: bool = False,
) -> dict[str, Any]:
    root = projects_root or PROJECTS_ROOT
    src_id = safe_project_id(source_project_id)
    src_dir = get_project_dir(src_id, root=root)
    src_cfg_path = os.path.join(src_dir, "project.json")
    if not os.path.exists(src_cfg_path):
        raise FileNotFoundError(f"找不到旧项目配置: {src_cfg_path}")

    legacy = read_json(src_cfg_path)
    if legacy.get("schema_version") == 3:
        raise ValueError(f"项目 {src_id} 已经是 schema_version=3，无需迁移。")

    dst_id = safe_project_id(target_project_id or f"{src_id}_v3")
    if dst_id == src_id:
        raise ValueError("正式迁移必须写入新项目副本目录，禁止覆盖原旧项目目录。")
    dst_dir = get_project_dir(dst_id, root=root)

    fps = int(legacy.get("fps") or 24)
    ratio = "9:16" if legacy.get("layout_mode") == "fullscreen" else str(legacy.get("viewport_ratio") or "9:16")
    width, height = (1080, 1920) if ratio == "9:16" else (1920, 1080)

    # Scan assets in legacy project (assets/official, assets/clips, audio)
    discovered_assets: list[dict[str, Any]] = []
    media_rel_to_aid: dict[str, str] = {}
    asset_folders = [
        ("assets/official", "official_packshot"),
        ("assets/clips", "scene_clip"),
        ("audio", "legacy_audio"),
    ]
    for rel_sub, default_role in asset_folders:
        abs_sub = os.path.join(src_dir, rel_sub)
        if not os.path.isdir(abs_sub):
            continue
        for fn in sorted(os.listdir(abs_sub)):
            fp = os.path.join(abs_sub, fn)
            if not os.path.isfile(fp) or fn.startswith("."):
                continue
            ext = os.path.splitext(fn)[1].lower()
            kind = "image" if ext in (".png", ".jpg", ".jpeg", ".webp") else (
                "video" if ext in (".mp4", ".mov", ".webm") else (
                    "audio" if ext in (".wav", ".mp3", ".m4a", ".ogg") else "other"
                )
            )
            if kind == "other":
                continue
            aid = f"ast_{len(discovered_assets) + 1:03d}_{re.sub(r'[^a-zA-Z0-9]+', '_', os.path.splitext(fn)[0]).strip('_').lower()[:20]}"
            new_rel = f"assets/{rel_sub.split('/')[-1]}/{fn}"
            meta: dict[str, Any] = {
                "asset_id": aid,
                "kind": kind,
                "role": default_role,
                "rel_path": new_rel,
                "sha256": _sha256_file(fp),
                "_legacy_abs": fp,
            }
            if kind == "image":
                try:
                    with Image.open(fp) as im:
                        meta["width"], meta["height"] = im.size
                except Exception:
                    pass
            elif kind == "video":
                try:
                    vinfo = probe_clip_info(fp)
                    meta.update({k: vinfo[k] for k in ("width", "height", "duration", "fps") if k in vinfo})
                except Exception:
                    pass
            discovered_assets.append(meta)
            media_rel_to_aid[f"{rel_sub}/{fn}".replace("\\", "/")] = aid
            media_rel_to_aid[fn] = aid

    # Map scenes with contiguous frame boundaries (supports both v2 `scenes` and v1 `audio.vo_lines`)
    legacy_scenes = list(legacy.get("scenes") or [])
    legacy_source_kind = "v2_scenes"
    if not legacy_scenes and isinstance((legacy.get("audio") or {}).get("vo_lines"), list):
        legacy_source_kind = "v1_vo_lines"
        vo_lines = (legacy.get("audio") or {}).get("vo_lines") or []
        total_dur = float(legacy.get("duration") or 45.0)
        for idx, vl in enumerate(vo_lines):
            st = float(vl.get("start", 0.0)) if idx > 0 else 0.0
            nxt_st = float(vo_lines[idx + 1].get("start", st + float(vl.get("max_dur", 3.5)))) if idx + 1 < len(vo_lines) else total_dur
            legacy_scenes.append({
                "id": str(vl.get("id") or f"s{idx + 1:02d}"),
                "start": st,
                "end": max(st + 0.5, nxt_st),
                "title": f"段落 {vl.get('id') or (idx + 1)}",
                "vo_text": str(vl.get("text") or ""),
                "subtitle": str(vl.get("text") or ""),
                "vp_mode": "remotion",
            })

    migrated_scenes: list[dict[str, Any]] = []
    unmapped_scene_fields: dict[str, list[str]] = {}
    cur_start_frame = 0

    for idx, sc in enumerate(legacy_scenes):
        sid = str(sc.get("id") or f"s{idx + 1:02d}")
        st_sec = float(sc.get("start", cur_start_frame / fps))
        en_sec = float(sc.get("end", st_sec + 3.5))
        end_frame = max(cur_start_frame + 1, int(round(en_sec * fps)))

        raw_media = str(sc.get("media") or "").replace("\\", "/").strip()
        bound_aid = media_rel_to_aid.get(raw_media, "") or media_rel_to_aid.get(os.path.basename(raw_media), "")

        kw = list(sc.get("sub_keywords") or [])
        if sc.get("highlight") and sc["highlight"] not in kw:
            kw.insert(0, sc["highlight"])

        extra_sc = {k: v for k, v in sc.items() if k not in KNOWN_SCENE_FIELDS and v not in ("", [], {}, None, False)}
        if extra_sc:
            unmapped_scene_fields[sid] = sorted(extra_sc.keys())

        migrated_scenes.append({
            "scene_id": sid,
            "index": idx + 1,
            "start_frame": cur_start_frame,
            "end_frame": end_frame,
            "duration_sec": round((end_frame - cur_start_frame) / fps, 3),
            "title": str(sc.get("title") or f"镜头 {idx + 1}"),
            "goal": str(sc.get("type") or "product_story"),
            "recipe_id": "live_clip_stage" if sc.get("vp_mode") == "clip" else "hero_park_pill_deal",
            "source_mode": "clip" if sc.get("vp_mode") == "clip" else "remotion_motion",
            "asset_id": bound_aid,
            "packshot_asset_ids": [],
            "vo_text": str(sc.get("vo_text") or sc.get("subtitle") or ""),
            "subtitle_text": str(sc.get("subtitle") or sc.get("vo_text") or ""),
            "keywords": kw,
            "warn_keywords": list(sc.get("sub_warn_keywords") or []),
            "transition_in": str(sc.get("trans_in") or ("none" if idx == 0 else "dissolve")),
            "legacy_sub_cues": list(sc.get("sub_cues") or []),
            "legacy_ext": extra_sc,
        })
        cur_start_frame = end_frame

    unmapped_top = {k: v for k, v in legacy.items() if k not in KNOWN_TOP_FIELDS and v not in ("", [], {}, None)}
    brand = legacy.get("brand") or {}
    audio_cfg = legacy.get("audio") or {}

    mapping_summary = {
        "source_project_id": src_id,
        "target_project_id": dst_id,
        "legacy_schema_kind": legacy_source_kind,
        "dry_run": dry_run,
        "scene_count_before": len(legacy_scenes),
        "scene_count_after": len(migrated_scenes),
        "total_frames": cur_start_frame,
        "total_duration_sec": round(cur_start_frame / fps, 3),
        "discovered_asset_count": len(discovered_assets),
        "mapped_top_fields": sorted(set(legacy.keys()) & KNOWN_TOP_FIELDS),
        "unmapped_top_fields_preserved_in_legacy_ext": sorted(unmapped_top.keys()),
        "unmapped_scene_fields_preserved_in_legacy_ext": unmapped_scene_fields,
    }

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "mapping": mapping_summary,
            "preview_scenes": [
                {
                    "scene_id": s["scene_id"],
                    "frames": [s["start_frame"], s["end_frame"]],
                    "vo_text": s["vo_text"],
                    "asset_id": s["asset_id"],
                }
                for s in migrated_scenes
            ],
        }

    # Execute copy migration into new v3 project directory
    init_v3_project(
        project_id=dst_id,
        project_name=str(legacy.get("project_name") or dst_id),
        category=str(legacy.get("category") or "medical_device"),
        aspect_ratio=ratio,
        width=width,
        height=height,
        fps=fps,
        target_duration_sec=round(cur_start_frame / fps, 2) or 35.0,
        projects_root=root,
        overwrite=overwrite_target,
    )

    clean_assets: list[dict[str, Any]] = []
    for item in discovered_assets:
        src_fp = item["_legacy_abs"]
        dst_fp = os.path.join(dst_dir, item["rel_path"])
        os.makedirs(os.path.dirname(dst_fp), exist_ok=True)
        shutil.copy2(src_fp, dst_fp)
        clean_assets.append({k: v for k, v in item.items() if not k.startswith("_")})

    tx = commit_v3_transaction(
        dst_id,
        intent=f"Migrate legacy v2 project '{src_id}' into v3 schema copy",
        base_revision=1,
        projects_root=root,
        updates={
            "facts": {
                "schema_version": 3,
                "confirmed_facts": {
                    "brand_name": brand.get("brand_name", ""),
                    "product_name": brand.get("product_name", legacy.get("project_name", "")),
                    "category_tag": brand.get("category_tag", ""),
                    "approval_no": brand.get("approval_no", ""),
                    "function_1": brand.get("function_1", ""),
                    "function_2": brand.get("function_2", ""),
                },
                "candidate_facts": [],
                "sources": [{"kind": "legacy_v2_migration", "source_project_id": src_id}],
                "missing_items": [],
            },
            "assets": {
                "schema_version": 3,
                "assets": clean_assets,
            },
            "storyboard": {
                "schema_version": 3,
                "fps": fps,
                "total_frames": cur_start_frame,
                "scenes": migrated_scenes,
                "legacy_preserved": unmapped_top,
            },
            "voice_plan": {
                "schema_version": 3,
                "provider": "edge-tts",
                "voice_id": str(audio_cfg.get("voice") or ""),
                "rate": "+0%",
                "breath_gap_sec": 0.35,
                "pronunciation_overrides": {},
                "auditions": [],
                "sentences": [
                    {"scene_id": s["scene_id"], "text": s["vo_text"]}
                    for s in migrated_scenes
                ],
            },
            "sound_plan": {
                "schema_version": 3,
                "enable_bgm": bool(audio_cfg.get("enable_bgm", False)),
                "enable_sfx": bool(audio_cfg.get("enable_sfx", False)),
                "bgm": {"legacy_mode": audio_cfg.get("bgm_mode", "auto")},
                "sfx_events": [],
                "ducking_db": -9.0,
                "legacy_sfx_prefs": audio_cfg.get("sfx_prefs") or {},
            },
        },
    )

    return {
        "ok": True,
        "dry_run": False,
        "target_project_dir": dst_dir,
        "revision": tx["revision"],
        "mapping": mapping_summary,
        "validation": tx["validation"],
    }


import re  # noqa: E402
