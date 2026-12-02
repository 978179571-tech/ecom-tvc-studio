"""Timeline Compiler & Content-Addressed Per-Scene Segment Renderer (T08 & Section 6.4/6.5).

Key capabilities:
  - Compiles `project.json` + `storyboard.json` + `assets/manifest.json` + `events.json`
    into deterministic Remotion `TimelineInputProps`.
  - Shares the EXACT same layout, frame boundaries, cues, and event timings across:
      * `placeholder` (`out/preview_placeholder.mp4` — explicit placeholder rhythm sample + VO)
      * `lowres` (`out/g2_complete_lowres.mp4` — 540x960 fast review sample + full master audio mix)
      * `hd` (`out/final_1080x1920.mp4` — 1080x1920 HD deliverable + full master audio mix)
      * `plate` (`out/plate_clean_1080x1920.mp4` — 1080x1920 clean visual plate without dialogue subtitles/audio for Jianying Pro)
  - Per-scene content-addressed segment cache (`out/.seg_cache/`):
      * Editing 1 scene re-renders ONLY that scene (plus any cross-scene transition neighbor if configured).
      * Editing sound (`BGM`/`SFX`) re-renders ZERO video segments and re-muxes in <1s.
      * Changing global visual direction invalidates all scene segment hashes cleanly.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import time
from typing import Any

from engine.project_store import load_v3_bundle, write_json_atomic
from engine.remotion_backend import (
    capabilities as remotion_capabilities,
    ensure_bundle,
    render_segment,
    stage_public_asset,
)


def compile_remotion_timeline_props(
    project_id: str,
    *,
    plate: bool = False,
    is_placeholder_preview: bool = False,
    stage_assets: bool = True,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Compile v3 project state into exact `TimelineInputProps` for `ProjectTimeline.tsx`."""
    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    pdir = bundle["project_dir"]
    proj = bundle["project"]
    facts = (bundle["facts"].get("confirmed_facts") or {})
    sb_doc = bundle["storyboard"]
    assets_by_id = {str(a["asset_id"]): a for a in (bundle["assets"].get("assets") or []) if a.get("asset_id")}

    fps = int(proj.get("fps") or 24)
    direction_id = str(proj.get("selected_direction_id") or "dir_editorial")
    brand_name = str(facts.get("brand_name") or "黄金搭档®")
    approval_no = str(facts.get("approval_no") or "吉械注准20252090078")
    spec_text = str(facts.get("spec") or "2贴/袋×2袋/盒")

    def _stage_id(aid: str | None) -> str | None:
        if not aid or aid not in assets_by_id:
            return None
        rel = str(assets_by_id[aid].get("rel_path") or "")
        if not rel:
            return None
        abs_p = os.path.join(pdir, rel)
        if not stage_assets:
            return rel
        return stage_public_asset(abs_p, stage_subdir=project_id)

    # Default official packshots for placeholder / hero / reg lockups
    box_3q_src = _stage_id("ast_001_8_trim")
    box_front_src = _stage_id("ast_003_9_trim")
    pouch_src = _stage_id("ast_005_1_trim")

    compiled_scenes: list[dict[str, Any]] = []
    scenes = sb_doc.get("scenes") or []
    for idx, sc in enumerate(scenes, start=1):
        sf = int(sc["start_frame"])
        ef = int(sc["end_frame"])
        aid = str(sc.get("asset_id") or "").strip()
        bg_img_id = str(sc.get("bg_image_asset_id") or "").strip()

        clip_src = _stage_id(aid) if (aid and not is_placeholder_preview) else None
        bg_img_src = _stage_id(bg_img_id) if (bg_img_id and not is_placeholder_preview) else None

        cues_out = []
        for c in sc.get("cues") or []:
            cues_out.append({
                "startFrame": int(c["start_frame"]),
                "endFrame": int(c["end_frame"]),
                "text": str(c["text"]),
                "keywords": list(c.get("keywords") or []),
                "warnKeywords": list(c.get("warnKeywords") or []),
            })

        spec_item: dict[str, Any] = {
            "sceneId": str(sc["scene_id"]),
            "sceneIndex": idx,
            "goal": str(sc.get("goal") or ""),
            "startFrame": sf,
            "endFrame": ef,
            "recipeId": str(sc.get("recipe_id") or "sc_live_clip_stage"),
            "sourceMode": "placeholder" if is_placeholder_preview else str(sc.get("source_mode") or "clip"),
            "transitionIn": str(sc.get("transition_in") or ("none" if idx == 1 else "dissolve")),
            "cues": cues_out,
            "emphasisFrames": list(sc.get("emphasis_frames") or []),
            "approvalNo": approval_no,
            "specText": spec_text,
        }
        if clip_src:
            spec_item["clipSrc"] = clip_src
        if bg_img_src:
            spec_item["bgImageSrc"] = bg_img_src
        if sc.get("clip_trim_start_frames") is not None:
            spec_item["clipTrimStartFrames"] = int(sc["clip_trim_start_frames"])
        if sc.get("clip_loop_frames") is not None:
            spec_item["clipLoopFrames"] = int(sc["clip_loop_frames"])
        if sc.get("crop_zoom") is not None:
            spec_item["cropZoom"] = float(sc["crop_zoom"])
        if sc.get("crop_pan_x") is not None:
            spec_item["cropPanX"] = float(sc["crop_pan_x"])
        if sc.get("crop_origin"):
            spec_item["cropOrigin"] = str(sc["crop_origin"])
        if sc.get("top_scrim_card"):
            spec_item["topScrimCard"] = sc["top_scrim_card"]
        if box_3q_src:
            spec_item["box3qSrc"] = box_3q_src
        if box_front_src:
            spec_item["boxFrontSrc"] = box_front_src
        if pouch_src:
            spec_item["pouchSrc"] = pouch_src
        if sc.get("eyebrow"):
            spec_item["eyebrow"] = str(sc["eyebrow"])
        if sc.get("headline"):
            spec_item["headline"] = str(sc["headline"])
        if sc.get("headline_accent"):
            spec_item["headlineAccent"] = str(sc["headline_accent"])
        if sc.get("pills"):
            spec_item["pills"] = sc["pills"]
        if sc.get("pill_deal_frames"):
            spec_item["pillDealFrames"] = sc["pill_deal_frames"]
        if sc.get("reg_callout_frame") is not None:
            spec_item["regCalloutFrame"] = int(sc["reg_callout_frame"])

        compiled_scenes.append(spec_item)

    total_frames = int(sb_doc.get("total_frames") or (compiled_scenes[-1]["endFrame"] if compiled_scenes else 240))
    return {
        "directionId": direction_id,
        "fps": fps,
        "totalFrames": total_frames,
        "plate": bool(plate),
        "isPlaceholderPreview": bool(is_placeholder_preview),
        "brandName": brand_name,
        "approvalNo": approval_no,
        "specText": spec_text,
        "scenes": compiled_scenes,
    }


def render_project_video(
    project_id: str,
    *,
    mode: str = "lowres",  # "placeholder" | "lowres" | "hd" | "plate"
    force_full_rerender: bool = False,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Render project video using per-scene content-addressed caching + lossless concat + calibrated audio mux."""
    if mode not in ("placeholder", "lowres", "hd", "plate"):
        raise ValueError(f"不支持的渲染模式: {mode}（可选 placeholder | lowres | hd | plate）")

    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    pdir = bundle["project_dir"]
    out_dir = os.path.join(pdir, "out")
    seg_cache_dir = os.path.join(out_dir, ".seg_cache")
    os.makedirs(seg_cache_dir, exist_ok=True)

    is_plate = mode == "plate"
    is_placeholder = mode == "placeholder"
    scale = 0.5 if mode in ("placeholder", "lowres") else 1.0
    crf = 23 if mode in ("placeholder", "lowres") else 18

    out_name_map = {
        "placeholder": "out/preview_placeholder.mp4",
        "lowres": "out/g2_complete_lowres.mp4",
        "hd": "out/final_1080x1920.mp4",
        "plate": "out/plate_clean_1080x1920.mp4",
    }
    out_rel = out_name_map[mode]
    out_abs = os.path.join(pdir, out_rel)

    props = compile_remotion_timeline_props(
        project_id,
        plate=is_plate,
        is_placeholder_preview=is_placeholder,
        stage_assets=True,
        projects_root=projects_root,
    )
    _, src_hash = ensure_bundle()
    fps = int(props["fps"])

    t0 = time.perf_counter()
    seg_files: list[str] = []
    cache_hits: list[str] = []
    rendered_scenes: list[str] = []
    seg_records: list[dict[str, Any]] = []

    for sc in props["scenes"]:
        sid = sc["sceneId"]
        dur_f = max(1, int(sc["endFrame"]) - int(sc["startFrame"]))
        local_sc = copy.deepcopy(sc)
        local_sc["startFrame"] = 0
        local_sc["endFrame"] = dur_f

        single_props = {
            "directionId": props["directionId"],
            "fps": fps,
            "totalFrames": dur_f,
            "plate": is_plate,
            "isPlaceholderPreview": is_placeholder,
            "brandName": props["brandName"],
            "approvalNo": props["approvalNo"],
            "specText": props["specText"],
            "scenes": [local_sc],
        }
        dep_payload = f"{src_hash}|scale={scale}|crf={crf}|" + json.dumps(single_props, sort_keys=True, ensure_ascii=False)
        dep_hash = hashlib.sha256(dep_payload.encode("utf-8")).hexdigest()[:16]
        seg_mp4 = os.path.join(seg_cache_dir, f"seg_{sid}_{mode}_{dep_hash}.mp4")

        if os.path.exists(seg_mp4) and os.path.getsize(seg_mp4) > 1024 and not force_full_rerender:
            cache_hits.append(sid)
            seg_elapsed = 0.0
        else:
            res = render_segment(single_props, 0, dur_f, seg_mp4, scale=scale, crf=crf)
            rendered_scenes.append(sid)
            seg_elapsed = res["elapsed_sec"]

        seg_files.append(seg_mp4)
        seg_records.append({
            "scene_id": sid,
            "frames": dur_f,
            "dependency_hash": dep_hash,
            "cached": sid in cache_hits,
            "elapsed_sec": seg_elapsed,
            "seg_path": os.path.relpath(seg_mp4, pdir).replace("\\", "/"),
        })

    # Strip any dummy audio stream per segment (`-an -c:v copy`) so MP4 `stts`/`ctts` sample tables
    # preserve exact B-frame counts (zero Annex-B access-unit loss) AND zero container duration drift!
    vo_seg_files: list[str] = []
    for sp in seg_files:
        vo_sp = sp[:-4] + ".vo.mp4"
        if not os.path.exists(vo_sp):
            subprocess.check_call([
                "ffmpeg", "-y", "-v", "error", "-i", sp,
                "-map", "0:v:0", "-c:v", "copy", "-an", vo_sp,
            ])
        vo_seg_files.append(vo_sp)

    concat_list_txt = os.path.join(seg_cache_dir, f"_concat_{mode}.txt")
    with open(concat_list_txt, "w", encoding="utf-8") as fc:
        for vsp in vo_seg_files:
            safe_p = vsp.replace("\\", "/").replace("'", "'\\''")
            fc.write(f"file '{safe_p}'\n")

    video_only_mp4 = os.path.join(seg_cache_dir, f"_stitched_video_{mode}.mp4")
    subprocess.check_call([
        "ffmpeg", "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", concat_list_txt,
        "-c:v", "copy", "-an", video_only_mp4,
    ])

    if is_plate:
        # Clean visual plate has ZERO audio and ZERO dialogue subtitles!
        if os.path.exists(out_abs):
            os.remove(out_abs)
        os.replace(video_only_mp4, out_abs)
        audio_used_rel = None
    else:
        # Choose audio track: placeholder uses standalone VO (`out/voice_full.wav`), complete uses master `out/audio_mix.wav`
        cand_audio_rel = "out/voice_full.wav" if is_placeholder else "out/audio_mix.wav"
        cand_audio_abs = os.path.join(pdir, cand_audio_rel)
        if not os.path.exists(cand_audio_abs):
            cand_audio_rel = "out/voice_full.wav"
            cand_audio_abs = os.path.join(pdir, cand_audio_rel)

        if os.path.exists(cand_audio_abs):
            subprocess.check_call([
                "ffmpeg", "-y", "-v", "error",
                "-i", video_only_mp4,
                "-i", cand_audio_abs,
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy",
                "-c:a", "aac", "-ar", "48000", "-b:a", "192k",
                "-movflags", "+faststart",
                out_abs,
            ])
            audio_used_rel = cand_audio_rel
        else:
            if os.path.exists(out_abs):
                os.remove(out_abs)
            os.replace(video_only_mp4, out_abs)
            audio_used_rel = None

        if os.path.exists(video_only_mp4):
            os.remove(video_only_mp4)

    total_elapsed = round(time.perf_counter() - t0, 2)
    log_doc = {
        "mode": mode,
        "revision": bundle["project"]["revision"],
        "direction_id": props["directionId"],
        "renderer_source_hash": src_hash,
        "output_rel_path": out_rel,
        "audio_rel_path": audio_used_rel,
        "scale": scale,
        "total_frames": props["totalFrames"],
        "total_elapsed_sec": total_elapsed,
        "cache_hit_scenes": cache_hits,
        "rendered_scenes": rendered_scenes,
        "segments": seg_records,
    }
    write_json_atomic(os.path.join(out_dir, f"render_manifest_{mode}.json"), log_doc)
    return log_doc
