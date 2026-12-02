"""Windows Jianying Pro (`12.0.x`) Editable Multi-Track Draft Exporter & Installer (T09).

Upstream reuse & attribution:
  - Adapts Video ShotCraft `jianying-export/windows_draft.py`, `jianying-export/mac_draft.py`,
    `jianying-export/aifl_promo.py`, and `references/jianying-export.md`
    (https://github.com/Vincentwei1021/video-shotcraft, commit `28c4648da`, Apache-2.0)
    on top of `pyJianYingDraft` (`0.3.1`, MIT).

Key Windows 12.0 adaptations discovered & verified on real machine:
  1. Auto-discovers user's configured `draft_root_path` from `%LOCALAPPDATA%\\JianyingPro\\User Data\\Projects\\com.lveditor.draft\\root_meta_info.json`
     without hardcoding any local machine path in source code.
  2. Populates `draft_meta_info.json` `draft_materials(type=0)` AND registers a backup-protected
     entry in `root_meta_info.json` (`all_draft_store` with `draft_json_file = ...\\draft_content.json`
     and `draft_is_infinite_canvas_draft = False`) so Jianying Pro 12.0 displays the draft immediately
     with zero "媒体丢失" warnings.
  3. Never overwrites existing user drafts: always creates a guaranteed-unique draft name when installing,
     and keeps a portable self-contained copy in `projects/<id>/out/jianying_export/<draft_name>/`.
  4. Enforces ShotCraft §3 microsecond boundary iron law (`Timerange(f2us(f0), f2us(f1) - f2us(f0))`)
     and aligns SFX via `sync_anchor_ms` without carrying over Remotion's AAC muxer offset.
"""

from __future__ import annotations

import copy
import json
import math
import os
import shutil
import subprocess
import time
import unicodedata
import uuid
from typing import Any

import pyJianYingDraft as draft

from engine.project_store import load_v3_bundle, write_json_atomic

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def jianying_running() -> bool:
    out = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq JianyingPro.exe", "/NH"],
        capture_output=True,
        text=True,
    ).stdout
    return "JianyingPro" in out


def discover_windows_jianying_paths() -> dict[str, str]:
    """Discover `root_meta_info.json` and the active `draft_root_path` dynamically on Windows."""
    meta_dir = os.path.expandvars(r"%LOCALAPPDATA%\JianyingPro\User Data\Projects\com.lveditor.draft")
    root_meta_path = os.path.join(meta_dir, "root_meta_info.json")
    draft_root = ""

    if os.path.exists(root_meta_path):
        try:
            with open(root_meta_path, "r", encoding="utf-8") as f:
                rm = json.load(f)
            for entry in rm.get("all_draft_store") or []:
                cand = str(entry.get("draft_root_path") or "").strip()
                if cand and os.path.isdir(cand):
                    draft_root = os.path.normpath(cand)
                    break
        except Exception:
            pass

    if not draft_root:
        for cand in (meta_dir, os.path.expanduser(r"~\JianyingPro Drafts")):
            if os.path.isdir(cand):
                draft_root = os.path.normpath(cand)
                break

    return {
        "meta_dir": meta_dir,
        "root_meta_path": root_meta_path if os.path.exists(root_meta_path) else "",
        "draft_root": draft_root,
    }


def _name_key(name: str) -> str:
    return unicodedata.normalize("NFC", name).casefold()


def _unique_filename(name: str, used_keys: set[str]) -> str:
    if _name_key(name) not in used_keys:
        return name
    stem, ext = os.path.splitext(name)
    i = 2
    while _name_key(f"{stem}-{i}{ext}") in used_keys:
        i += 1
    return f"{stem}-{i}{ext}"


def ensure_unique_draft_name(base_name: str, draft_root: str, root_meta_path: str = "") -> str:
    """Guarantee a brand-new unique draft name so existing user drafts are NEVER overwritten."""
    clean = "".join(c if c not in r'\/:*?"<>|' else "_" for c in base_name.strip()) or "ecom_tvc_draft"
    existing_names: set[str] = set()
    if draft_root and os.path.isdir(draft_root):
        for fn in os.listdir(draft_root):
            existing_names.add(_name_key(fn))
    if root_meta_path and os.path.exists(root_meta_path):
        try:
            with open(root_meta_path, "r", encoding="utf-8") as f:
                rm = json.load(f)
            for e in rm.get("all_draft_store") or []:
                if e.get("draft_name"):
                    existing_names.add(_name_key(str(e["draft_name"])))
        except Exception:
            pass

    if _name_key(clean) not in existing_names:
        return clean
    idx = 2
    while _name_key(f"{clean}_{idx}") in existing_names:
        idx += 1
    return f"{clean}_{idx}"


def _material_records(content: dict[str, Any], now_us: int) -> list[dict[str, Any]]:
    """Build `draft_materials(type=0)` pool entries (adapted from ShotCraft `mac_draft.py`)."""
    records: list[dict[str, Any]] = []
    for kind, metetype in (("videos", None), ("audios", "music")):
        for m in content.get("materials", {}).get(kind, []):
            records.append({
                "create_time": now_us // 1_000_000,
                "duration": m["duration"],
                "extra_info": m.get("material_name") or m.get("name") or os.path.basename(m["path"]),
                "file_Path": m["path"],
                "height": m.get("height", 0),
                "id": str(uuid.uuid4()),
                "import_time": now_us // 1_000_000,
                "import_time_ms": now_us,
                "item_source": 1,
                "md5": "",
                "metetype": metetype or ("photo" if m.get("type") == "photo" else "video"),
                "roughcut_time_range": {"duration": -1, "start": -1},
                "sub_time_range": {"duration": -1, "start": -1},
                "type": 0,
                "width": m.get("width", 0),
            })
    return records


def _bundle_and_finalize_draft_folder(
    draft_dir: str,
    draft_name: str,
    target_parent_root: str,
) -> dict[str, Any]:
    """Bundle all referenced media into `<draft_dir>/Resources/`, rewrite paths to `<target_parent_root>/<draft_name>/Resources/...`,
    populate `draft_meta_info.json` (`draft_materials(type=0)`), and extract `draft_cover.jpg`.
    """
    content_path = os.path.join(draft_dir, "draft_content.json")
    meta_path = os.path.join(draft_dir, "draft_meta_info.json")
    with open(content_path, "r", encoding="utf-8") as f:
        content = json.load(f)
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    res_dir = os.path.join(draft_dir, "Resources")
    os.makedirs(res_dir, exist_ok=True)
    final_fold = os.path.join(target_parent_root, draft_name)
    final_res = os.path.join(final_fold, "Resources")

    mapping: dict[str, str] = {}
    used_keys: set[str] = set()
    total_bytes = 0

    for kind in ("videos", "audios"):
        for m in content.get("materials", {}).get(kind, []):
            src = str(m["path"])
            if src not in mapping:
                if os.path.exists(src):
                    u_name = _unique_filename(os.path.basename(src), used_keys)
                    used_keys.add(_name_key(u_name))
                    dst_local = os.path.join(res_dir, u_name)
                    if os.path.abspath(src) != os.path.abspath(dst_local):
                        shutil.copy2(src, dst_local)
                    total_bytes += os.path.getsize(dst_local)
                    mapping[src] = os.path.join(final_res, u_name).replace("\\", "/")
                else:
                    raise FileNotFoundError(f"剪映草稿打包缺少源媒体文件: {src}")
            m["path"] = mapping[src]

    now_us = int(time.time() * 1_000_000)
    records = _material_records(content, now_us)
    fold_fwd = final_fold.replace("\\", "/")
    root_fwd = target_parent_root.replace("\\", "/")

    draft_id = str(meta.get("draft_id") or uuid.uuid4()).upper()
    meta.update({
        "draft_id": draft_id,
        "draft_fold_path": fold_fwd,
        "draft_root_path": root_fwd,
        "draft_name": draft_name,
        "tm_draft_create": now_us,
        "tm_draft_modified": now_us,
        "tm_duration": content["duration"],
        "draft_timeline_materials_size_": total_bytes,
    })
    for group in meta.get("draft_materials", []):
        if group.get("type") == 0:
            group["value"] = records

    # Extract `draft_cover.jpg` from bundled video resource
    videos = content.get("materials", {}).get("videos", [])
    cover_jpg = os.path.join(draft_dir, "draft_cover.jpg")
    if videos:
        first_local = os.path.join(res_dir, os.path.basename(videos[0]["path"]))
        if os.path.exists(first_local):
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-ss", "1.0", "-i", first_local, "-frames:v", "1", cover_jpg],
                check=False,
            )

    write_json_atomic(content_path, content)
    write_json_atomic(meta_path, meta)

    return {
        "draft_id": draft_id,
        "draft_name": draft_name,
        "fold_path_fwd": fold_fwd,
        "root_path_fwd": root_fwd,
        "duration_us": int(content["duration"]),
        "materials_size": total_bytes,
        "tm_us": now_us,
    }


def _build_windows_registry_entry(info: dict[str, Any]) -> dict[str, Any]:
    fold = info["fold_path_fwd"]
    return {
        "cloud_draft_cover": False,
        "cloud_draft_sync": False,
        "draft_cloud_last_action_download": False,
        "draft_cloud_purchase_info": "",
        "draft_cloud_template_id": "",
        "draft_cloud_tutorial_info": "",
        "draft_cloud_videocut_purchase_info": "",
        "draft_cover": f"{fold}\\draft_cover.jpg",
        "draft_fold_path": fold,
        "draft_id": info["draft_id"],
        "draft_is_ai_shorts": False,
        "draft_is_cloud_temp_draft": False,
        "draft_is_infinite_canvas_draft": False,
        "draft_is_invisible": False,
        "draft_is_pippit_draft": False,
        "draft_is_web_article_video": False,
        "draft_json_file": f"{fold}\\draft_content.json",
        "draft_name": info["draft_name"],
        "draft_new_version": "",
        "draft_root_path": info["root_path_fwd"],
        "draft_timeline_materials_size": info["materials_size"],
        "draft_type": "",
        "draft_web_article_video_enter_from": "",
        "pippit_avatar_url": "",
        "pippit_extra_info": "",
        "pippit_id": "",
        "pippit_user_name": "",
        "streaming_edit_draft_ready": True,
        "tm_draft_cloud_completed": "",
        "tm_draft_cloud_entry_id": -1,
        "tm_draft_cloud_modified": 0,
        "tm_draft_cloud_parent_entry_id": -1,
        "tm_draft_cloud_space_id": -1,
        "tm_draft_cloud_user_id": -1,
        "tm_draft_create": info["tm_us"],
        "tm_draft_modified": info["tm_us"],
        "tm_draft_removed": 0,
        "tm_duration": info["duration_us"],
    }


def verify_installed_draft(draft_folder_path: str) -> dict[str, Any]:
    """Post-build/install audit: verify track counts, segment counts, and `os.path.exists` on every material."""
    content_p = os.path.join(draft_folder_path, "draft_content.json")
    meta_p = os.path.join(draft_folder_path, "draft_meta_info.json")
    content = json.loads(open(content_p, encoding="utf-8").read())
    meta = json.loads(open(meta_p, encoding="utf-8").read())

    missing_files: list[str] = []
    checked_files: list[str] = []
    for kind in ("videos", "audios"):
        for m in content.get("materials", {}).get(kind, []):
            mp = os.path.normpath(str(m["path"]))
            checked_files.append(mp)
            if not os.path.exists(mp):
                missing_files.append(mp)

    track_summary = [
        {"type": t.get("type"), "name": t.get("name", ""), "segment_count": len(t.get("segments") or [])}
        for t in (content.get("tracks") or [])
    ]
    return {
        "ok": len(missing_files) == 0 and len(track_summary) >= 4,
        "draft_folder": draft_folder_path,
        "duration_us": content.get("duration", 0),
        "duration_sec": round(float(content.get("duration", 0)) / 1_000_000.0, 4),
        "track_count": len(track_summary),
        "tracks": track_summary,
        "checked_media_count": len(checked_files),
        "missing_media": missing_files,
        "has_cover": os.path.exists(os.path.join(draft_folder_path, "draft_cover.jpg")),
        "registered_pool_count": sum(
            len(g.get("value") or []) for g in (meta.get("draft_materials") or []) if g.get("type") == 0
        ),
    }


def export_project_to_jianying(
    project_id: str,
    *,
    draft_name_prefix: str = "",
    plate_rel_path: str = "out/plate_clean_1080x1920.mp4",
    max_scenes: int | None = None,
    install_to_jianying: bool = False,
    custom_draft_root: str | None = None,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Export a v3 project (full 9-shot or N-shot smoke subset) into a portable Jianying Pro draft
    under `out/jianying_export/<draft_name>/`, and optionally install as a NEW unique draft into
    Windows Jianying Pro (`12.0.x`) without ever overwriting existing user drafts.
    """
    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    pdir = bundle["project_dir"]
    proj = bundle["project"]
    sb_doc = bundle["storyboard"]
    vp_doc = bundle["voice_plan"]
    sp_doc = bundle["sound_plan"]

    fps = int(proj.get("fps") or 24)
    width = int(proj.get("width") or 1080)
    height = int(proj.get("height") or 1920)
    rev = int(proj.get("revision") or 1)

    plate_abs = os.path.join(pdir, plate_rel_path)
    if not os.path.exists(plate_abs):
        raise FileNotFoundError(
            f"未找到无字幕干净视觉底片 `{plate_rel_path}`，请先运行 `cli.py render --project {project_id} --mode plate`。"
        )

    def f2us(frame_idx: int) -> int:
        return int(round(frame_idx * 1_000_000.0 / float(fps)))

    all_scenes = sb_doc.get("scenes") or []
    scenes = all_scenes[:max_scenes] if max_scenes is not None else all_scenes
    if not scenes:
        raise ValueError("storyboard.json 中没有可导出的镜头")

    total_f = int(scenes[-1]["end_frame"])
    total_us = f2us(total_f)

    # Determine target roots & guaranteed-unique draft name
    jy_paths = discover_windows_jianying_paths()
    active_jy_root = os.path.normpath(custom_draft_root) if custom_draft_root else jy_paths["draft_root"]
    root_meta_path = jy_paths["root_meta_path"]

    if install_to_jianying:
        if jianying_running():
            raise RuntimeError("检测到剪映专业版 (JianyingPro.exe) 正在运行，为保护注册表一致性，请先退出剪映后再安装草稿。")
        if not active_jy_root:
            raise FileNotFoundError("未找到本机剪映草稿根目录，请通过 --draft-root 显式指定。")

    suffix = f"smoke{len(scenes)}" if max_scenes is not None else f"v3_r{rev}"
    raw_base = draft_name_prefix or f"{project_id}_{suffix}"
    unique_name = (
        ensure_unique_draft_name(raw_base, active_jy_root, root_meta_path)
        if install_to_jianying
        else raw_base
    )

    stage_parent = os.path.join(pdir, "out", "jianying_export")
    os.makedirs(stage_parent, exist_ok=True)
    stage_draft_dir = os.path.join(stage_parent, unique_name)
    if os.path.exists(stage_draft_dir):
        shutil.rmtree(stage_draft_dir)

    # 1. Create pyJianYingDraft ScriptFile in staging directory (`maintrack_adsorb=False` for free shot reordering!)
    folder = draft.DraftFolder(stage_parent)
    script = folder.create_draft(
        unique_name,
        width,
        height,
        fps=fps,
        maintrack_adsorb=False,
        allow_replace=True,
    )
    script.append_track(draft.TrackSpec(draft.TrackType.video, name="底片_分镜"))
    script.append_track(draft.TrackSpec(draft.TrackType.text, name="字幕ZH"))
    script.append_track(draft.TrackSpec(draft.TrackType.audio, name="VO_配音"))
    script.append_track(draft.TrackSpec(draft.TrackType.audio, name="BGM_音乐"))

    # 2. Slice clean `plate.mp4` into per-shot segments (`Timerange(f2us(f0), f2us(f1) - f2us(f0))`)
    plate_mat = draft.VideoMaterial(plate_abs)
    caption_count = 0
    zh_style = draft.TextStyle(
        size=9.0,  # Calibrated on real Windows JianyingPro 12.0.0.14934 9:16 (1080x1920) canvas (~54px)
        bold=True,
        color=(1.0, 1.0, 1.0),
        align=1,
    )
    zh_border = draft.TextBorder(alpha=0.88, color=(0.09, 0.05, 0.06), width=36.0)
    zh_clip = draft.ClipSettings(transform_y=-0.72)

    included_scene_ids = {str(s["scene_id"]) for s in scenes}
    for sc in scenes:
        sf = int(sc["start_frame"])
        ef = int(sc["end_frame"])
        s_us = f2us(sf)
        e_us = min(f2us(ef), plate_mat.duration)
        if e_us <= s_us:
            continue
        seg_rng = draft.Timerange(s_us, e_us - s_us)
        script.add_segment(
            draft.VideoSegment(plate_mat, seg_rng, source_timerange=seg_rng),
            "底片_分镜",
        )

        # Add native editable Chinese subtitles on `字幕ZH` track
        for cue in sc.get("cues") or []:
            cf0 = sf + int(cue["start_frame"])
            cf1 = min(ef, sf + int(cue["end_frame"]))
            if cf1 <= cf0:
                continue
            c_rng = draft.Timerange(f2us(cf0), f2us(cf1) - f2us(cf0))
            script.add_segment(
                draft.TextSegment(
                    str(cue["text"]),
                    c_rng,
                    style=zh_style,
                    border=zh_border,
                    clip_settings=zh_clip,
                ),
                "字幕ZH",
            )
            caption_count += 1

    # 3. Independent per-sentence `VO_配音` segments (allows nudging/replacing individual lines!)
    vo_seg_count = 0
    prev_vo_end_us = 0
    for sent in vp_doc.get("sentences") or []:
        if str(sent.get("scene_id")) not in included_scene_ids:
            continue
        wav_abs = os.path.join(pdir, str(sent["wav_rel_path"]))
        if not os.path.exists(wav_abs):
            continue
        vo_mat = draft.AudioMaterial(wav_abs)
        start_us = max(prev_vo_end_us, int(round(float(sent["vo_project_start_ms"]) * 1000.0)))
        dur_us = min(vo_mat.duration, max(10_000, total_us - start_us))
        if dur_us <= 0 or start_us >= total_us:
            continue
        script.add_segment(
            draft.AudioSegment(
                vo_mat,
                draft.Timerange(start_us, dur_us),
                source_timerange=draft.Timerange(0, dur_us),
                volume=1.0,
            ),
            "VO_配音",
        )
        prev_vo_end_us = start_us + dur_us
        vo_seg_count += 1

    # 4. Independent `BGM_音乐` track (ducked musical bed so playback matches G2 mix out-of-the-box, swappable in 1 click)
    bgm_ducked_abs = os.path.join(pdir, "out", "bgm_bed_ducked.wav")
    bgm_raw_abs = os.path.join(pdir, str(((sp_doc.get("bgm") or {}).get("selected") or {}).get("rel_path") or "sound/bgm_warm_editorial.wav"))
    chosen_bgm = bgm_ducked_abs if os.path.exists(bgm_ducked_abs) else bgm_raw_abs
    bgm_added = False
    if os.path.exists(chosen_bgm):
        bgm_mat = draft.AudioMaterial(chosen_bgm)
        bgm_dur_us = min(bgm_mat.duration, total_us)
        if bgm_dur_us > 0:
            script.add_segment(
                draft.AudioSegment(
                    bgm_mat,
                    draft.Timerange(0, bgm_dur_us),
                    source_timerange=draft.Timerange(0, bgm_dur_us),
                    volume=1.0,
                ),
                "BGM_音乐",
            )
            bgm_added = True

    # 5. Greedy non-overlapping `SFX1..N` lanes (ShotCraft §4: align `sync_anchor_ms`, exclude Remotion AAC offset!)
    sfx_candidates: list[tuple[int, int, int, Any, float]] = []
    for cue in (sp_doc.get("sfx") or {}).get("cues") or []:
        if str(cue.get("scene_id")) not in included_scene_ids:
            continue
        sfx_abs = os.path.join(REPO_ROOT, str(cue["rel_repo_path"]))
        if not os.path.exists(sfx_abs):
            continue
        s_mat = draft.AudioMaterial(sfx_abs)
        target_ms = float(cue["target_event_ms"])
        sync_ms = float(cue["sync_anchor_ms"])
        raw_start_ms = target_ms - sync_ms  # NO Remotion AAC pipeline_offset_ms here!
        if raw_start_ms < 0.0:
            src_trim_us = int(round(-raw_start_ms * 1000.0))
            tl_start_us = 0
        else:
            src_trim_us = int(round(float(cue.get("asset_trim_start_ms") or 0.0) * 1000.0))
            tl_start_us = int(round(raw_start_ms * 1000.0))

        want_dur_us = int(round(float(cue.get("play_duration_ms") or 300.0) * 1000.0))
        avail_us = max(0, s_mat.duration - src_trim_us)
        dur_us = min(want_dur_us, avail_us, max(0, total_us - tl_start_us))
        if dur_us <= 20_000 or tl_start_us >= total_us:
            continue
        vol_lin = round(min(1.0, 10.0 ** (float(cue.get("gain_db", -17.0)) / 20.0)), 4)
        sfx_candidates.append((tl_start_us, dur_us, src_trim_us, s_mat, vol_lin))

    lanes_end: list[int] = []
    placed_sfx: list[tuple[int, int, int, int, Any, float]] = []
    for tl_s, dur_u, src_t, s_mat, vol_l in sorted(sfx_candidates, key=lambda x: x[0]):
        lane_idx = next((i for i, l_end in enumerate(lanes_end) if l_end <= tl_s), len(lanes_end))
        if lane_idx == len(lanes_end):
            lanes_end.append(0)
        lanes_end[lane_idx] = tl_s + dur_u
        placed_sfx.append((lane_idx, tl_s, dur_u, src_t, s_mat, vol_l))

    for i in range(len(lanes_end)):
        script.append_track(draft.TrackSpec(draft.TrackType.audio, name=f"SFX_{i + 1}"))
    for lane_idx, tl_s, dur_u, src_t, s_mat, vol_l in placed_sfx:
        script.add_segment(
            draft.AudioSegment(
                s_mat,
                draft.Timerange(tl_s, dur_u),
                source_timerange=draft.Timerange(src_t, dur_u),
                volume=vol_l,
            ),
            f"SFX_{lane_idx + 1}",
        )

    script.save()

    # 6. First finalize the portable copy in `stage_draft_dir` (referencing its own `Resources/`)
    _bundle_and_finalize_draft_folder(stage_draft_dir, unique_name, stage_parent)

    export_readme = {
        "project_id": project_id,
        "revision": rev,
        "draft_name": unique_name,
        "tested_jianying_version": "Windows JianyingPro 12.0.0.14934",
        "editable_layers": {
            "shots_video_track": f"底片_分镜 ({len(scenes)} 个独立切段，可自由重排/变速/删减/调色)",
            "chinese_subtitles_track": f"字幕ZH ({caption_count} 条原生可编辑中文字幕，可改文案/字体/字号/颜色)",
            "voiceover_track": f"VO_配音 ({vo_seg_count} 条独立分句干声 WAV)",
            "bgm_track": f"BGM_音乐 ({'1 条完整暖调底乐，可一键静音或替换音乐' if bgm_added else '未启用'})",
            "sfx_tracks": f"SFX_1..{len(lanes_end)} ({len(placed_sfx)} 个帧对齐拟音片段)",
        },
        "baked_in_plate_note": "镜头内部高定排版动效（如 s02 标题卡、s03 顶部磨砂说明卡、s05 三连发牌胶囊、s08 矢量准星核验卡）已烘焙进无对白字幕的干净底片；剪映保存草稿后将单向升级加密，后续大改请回源项目重导新版本草稿。",
    }
    write_json_atomic(os.path.join(stage_draft_dir, "EXPORT_README.json"), export_readme)
    portable_audit = verify_installed_draft(stage_draft_dir)

    installed_path = ""
    registry_backup = ""
    installed_audit = None

    if install_to_jianying:
        target_dir = os.path.join(active_jy_root, unique_name)
        shutil.copytree(stage_draft_dir, target_dir)
        try:
            # Rewrite installed copy's internal paths to point to `target_dir/Resources/...`
            info = _bundle_and_finalize_draft_folder(target_dir, unique_name, active_jy_root)
            if root_meta_path and os.path.exists(root_meta_path):
                with open(root_meta_path, "r", encoding="utf-8") as f:
                    rm_doc = json.load(f)
                registry_backup = root_meta_path + time.strftime(".%Y%m%d-%H%M%S.bak")
                shutil.copy2(root_meta_path, registry_backup)
                rm_doc["all_draft_store"] = [
                    e for e in (rm_doc.get("all_draft_store") or []) if e.get("draft_name") != unique_name
                ]
                rm_doc["all_draft_store"].insert(0, _build_windows_registry_entry(info))
                write_json_atomic(root_meta_path, rm_doc)
            installed_path = target_dir
            installed_audit = verify_installed_draft(target_dir)
        except Exception:
            if os.path.exists(target_dir):
                shutil.rmtree(target_dir, ignore_errors=True)
            if registry_backup and os.path.exists(registry_backup) and root_meta_path:
                shutil.copy2(registry_backup, root_meta_path)
            raise

    return {
        "ok": portable_audit["ok"] and (installed_audit["ok"] if installed_audit else True),
        "draft_name": unique_name,
        "scene_count": len(scenes),
        "caption_count": caption_count,
        "vo_segment_count": vo_seg_count,
        "sfx_cue_count": len(placed_sfx),
        "sfx_track_count": len(lanes_end),
        "portable_stage_dir": stage_draft_dir,
        "portable_audit": portable_audit,
        "installed": install_to_jianying,
        "installed_draft_dir": installed_path,
        "registry_backup": registry_backup,
        "installed_audit": installed_audit,
        "export_readme": export_readme,
    }


def uninstall_jianying_draft(draft_name: str, custom_draft_root: str | None = None) -> dict[str, Any]:
    """Cleanly remove a test/smoke draft from Windows Jianying Pro (`12.0.x`) and its `root_meta_info.json`."""
    if jianying_running():
        raise RuntimeError("剪映正在运行，请先退出后再清理测试草稿")
    jy_paths = discover_windows_jianying_paths()
    active_root = os.path.normpath(custom_draft_root) if custom_draft_root else jy_paths["draft_root"]
    root_meta_path = jy_paths["root_meta_path"]
    target_dir = os.path.join(active_root, draft_name)

    removed_dir = False
    if os.path.isdir(target_dir):
        shutil.rmtree(target_dir)
        removed_dir = True

    if root_meta_path and os.path.exists(root_meta_path):
        with open(root_meta_path, "r", encoding="utf-8") as f:
            rm_doc = json.load(f)
        before_n = len(rm_doc.get("all_draft_store") or [])
        rm_doc["all_draft_store"] = [
            e for e in (rm_doc.get("all_draft_store") or []) if e.get("draft_name") != draft_name
        ]
        if len(rm_doc["all_draft_store"]) != before_n:
            write_json_atomic(root_meta_path, rm_doc)

    return {"ok": True, "draft_name": draft_name, "removed_dir": removed_dir}
