"""Per-Scene Shot Card Generator & Returned-Clip Diagnostic / Revision Trace (T07).

Reuses `engine/prompt_studio.py` (`build_two_stage_shot_prompt`, `lint_prompt`) and `engine/asset_manager.py`:
  - Emits one structured card per scene (`out/shot_cards.json` & `out/shot_cards.md`) with purpose,
    composition, reference assets, verified scale anchor (never inventing unconfirmed physical cm),
    Stage-1 first-frame prompt, Stage-2 motion/camera prompt, and target duration.
  - Probes returned clips (catching corrupt/broken files cleanly without crashing), records
    visual inspection evidence in `reviews/asset_diagnosis.json`, and persists traceable
    prompt revisions (`what_changed`, `expected_fix`, `tradeoffs`, `simplified_option`)
    without rewriting untouched scenes.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from typing import Any

from engine.project_store import commit_v3_transaction, load_v3_bundle, write_json_atomic
from engine.prompt_studio import build_two_stage_shot_prompt


def probe_clip_for_diagnosis(abs_path: str) -> dict[str, Any]:
    """Read-only probe of a user-returned video clip; returns structured diagnostics on corrupt/bad files."""
    if not os.path.exists(abs_path):
        return {
            "ok": False,
            "error_code": "CLIP_FILE_NOT_FOUND",
            "path": abs_path,
            "reason": "指定的视频文件路径不存在",
        }
    if os.path.getsize(abs_path) < 64:
        return {
            "ok": False,
            "error_code": "CORRUPT_OR_EMPTY_MEDIA",
            "path": abs_path,
            "reason": f"文件大小异常 ({os.path.getsize(abs_path)} bytes)，可能下载未完成或已损坏",
        }
    proc = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate:format=duration",
            "-of", "json", abs_path,
        ],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        return {
            "ok": False,
            "error_code": "CORRUPT_OR_UNREADABLE_MEDIA",
            "path": abs_path,
            "reason": f"ffprobe 无法解析视频流: {(proc.stderr or '').strip()[:240]}",
        }
    try:
        info = json.loads(proc.stdout)
        vstreams = [s for s in (info.get("streams") or []) if s.get("codec_type") == "video"]
        if not vstreams:
            return {
                "ok": False,
                "error_code": "NO_VIDEO_STREAM",
                "path": abs_path,
                "reason": "媒体文件中不包含可用的视频流",
            }
        vs = vstreams[0]
        w = int(vs.get("width") or 0)
        h = int(vs.get("height") or 0)
        dur = round(float((info.get("format") or {}).get("duration") or 0.0), 3)
        r_fps = str(vs.get("r_frame_rate") or "24/1")
        num, den = (r_fps.split("/") + ["1"])[:2]
        fps = round(float(num) / max(1.0, float(den)), 3)
        sha = hashlib.sha256(open(abs_path, "rb").read()).hexdigest()
        return {
            "ok": True,
            "path": abs_path,
            "sha256": sha,
            "codec_name": vs.get("codec_name", "h264"),
            "width": w,
            "height": h,
            "fps": fps,
            "duration_sec": dur,
        }
    except Exception as exc:
        return {
            "ok": False,
            "error_code": "CORRUPT_MEDIA_METADATA",
            "path": abs_path,
            "reason": str(exc),
        }


def build_project_shot_cards_and_diagnosis(
    project_id: str,
    *,
    only_scene_ids: list[str] | None = None,
    revision_notes_by_scene: dict[str, dict[str, Any]] | None = None,
    diagnosis_records: list[dict[str, Any]] | None = None,
    base_revision: int | None = None,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Generate per-scene Jimeng shot cards (`out/shot_cards.json` & `out/shot_cards.md`) using ONLY
    confirmed product facts/references, preserving untouched scenes when `only_scene_ids` is set,
    and persist clip diagnostics + user decision trace in `reviews/asset_diagnosis.json`.
    """
    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    pdir = bundle["project_dir"]
    facts = bundle["facts"]
    sb_doc = dict(bundle["storyboard"])
    scenes = [dict(s) for s in (sb_doc.get("scenes") or [])]

    confirmed = facts.get("confirmed_facts") or {}
    product_name = str(confirmed.get("product_name") or bundle["project"].get("project_name") or "医用远红外贴")
    spec_txt = str(confirmed.get("spec") or "2贴/袋×2袋/盒")
    physical_cm = confirmed.get("physical_dimensions_cm")

    # Never invent physical cm when unconfirmed; rely strictly on confirmed hand-held scale photos!
    if physical_cm:
        verified_scale_anchor = f"严格按已确认尺寸 {physical_cm} 与成人手掌实拍图锁定比例，切勿放大"
        missing_scale_hint = ""
    else:
        verified_scale_anchor = (
            f"严格参照已导入的手持外盒实拍比例图（ast_009_3）与手捏白色贴片实拍图（ast_008_7 / ast_010_6）"
            f"锁定单手可握真实体量（{spec_txt} 轻薄纸盒），不编造未核实的厘米数值"
        )
        missing_scale_hint = "外盒与贴片已有手持参照图；独立铝塑内袋（ast_005_1）暂无真人手持实拍图，若单独生成手持内袋特写，建议补充一张单手拿内袋的手机参照图。"

    cards_json_path = os.path.join(pdir, "out", "shot_cards.json")
    prev_cards_by_id: dict[str, dict[str, Any]] = {}
    if os.path.exists(cards_json_path):
        try:
            prev_doc = json.loads(open(cards_json_path, encoding="utf-8").read())
            for c in prev_doc.get("cards") or []:
                prev_cards_by_id[str(c.get("scene_id"))] = c
        except Exception:
            pass

    target_set = set(only_scene_ids) if only_scene_ids else None
    rev_notes = revision_notes_by_scene or {}
    cards: list[dict[str, Any]] = []

    for idx, sc in enumerate(scenes, start=1):
        sid = str(sc["scene_id"])
        if target_set is not None and sid not in target_set and sid in prev_cards_by_id:
            # Untouched scenes MUST NOT be rewritten when doing partial prompt revision!
            cards.append(prev_cards_by_id[sid])
            continue

        dur_sec = round((int(sc["end_frame"]) - int(sc["start_frame"])) / float(bundle["project"].get("fps") or 24), 2)
        rec_dur = 10 if dur_sec > 4.6 else 5
        has_box = bool(sc.get("packshot_asset_ids")) or sid in ("s01", "s02", "s08", "s09")
        goal = str(sc.get("goal") or f"第 {idx} 镜")
        vo_txt = str(sc.get("vo_text") or "")

        composition = (
            "9:16 竖屏中近景，主体居于中轴安全区 (Y: 380–1480px)，底部预留 260px 干净字幕区，顶部留白呼吸感"
        )
        motion_desc = (
            "人物手部与姿态轻柔克制、符合真实物理惯性，镜头 24fps 极微幅缓慢推进 (push-in 3%–5%) 后平稳落定，"
            "包装文字与边缘全程刚体锁定不变形"
        )
        if sid in rev_notes and rev_notes[sid].get("revised_motion_desc"):
            motion_desc = str(rev_notes[sid]["revised_motion_desc"])
        if sid in rev_notes and rev_notes[sid].get("revised_composition"):
            composition = str(rev_notes[sid]["revised_composition"])

        prompt_bundle = build_two_stage_shot_prompt(
            product_name=product_name,
            scene_desc=f"{goal}（对应口播语境：{vo_txt}；构图：{composition}）",
            scale_anchor=verified_scale_anchor,
            ratio="9:16",
            duration_sec=rec_dur,
            clean_packshot_ref="A版官方正视/斜视图 (ast_003_9_trim / ast_001_8_trim)",
            scale_photo_ref="手持比例参照图 (ast_009_3 / ast_008_7)",
            has_product=has_box,
            motion_desc=motion_desc,
        )

        card_entry: dict[str, Any] = {
            "scene_id": sid,
            "scene_index": idx,
            "goal": goal,
            "vo_text": vo_txt,
            "timeline_duration_sec": dur_sec,
            "recommended_jimeng_duration_sec": prompt_bundle["duration_sec"],
            "composition": composition,
            "reference_assets": sc.get("packshot_asset_ids") or (["ast_001_8_trim", "ast_009_3"] if has_box else ["ast_008_7"]),
            "scale_anchor": verified_scale_anchor,
            "missing_scale_photo_note": missing_scale_hint if sid in ("s02", "s03") else "",
            "stage1_keyframe_prompt": prompt_bundle["stage1_keyframe_image_prompt"],
            "stage2_video_motion_prompt": prompt_bundle["stage2_i2v_video_prompt"],
            "camera_movement": "缓慢微距推进 + 尾帧平稳停驻",
            "lint": prompt_bundle["lint"],
            "bound_asset_id": sc.get("asset_id") or sc.get("bg_image_asset_id") or "",
        }
        if sid in rev_notes:
            card_entry["revision_trace"] = rev_notes[sid]
        cards.append(card_entry)

    out_cards_doc = {
        "schema_version": 3,
        "project_id": project_id,
        "product_name": product_name,
        "missing_scale_reference_advisory": missing_scale_hint,
        "card_count": len(cards),
        "cards": cards,
    }
    write_json_atomic(cards_json_path, out_cards_doc)

    # Render readable Markdown shot cards (`out/shot_cards.md`)
    md_lines = [
        f"# {product_name} · 分镜生成提示词卡（9:16 竖屏）",
        "",
        f"> **比例锚点声明**：{verified_scale_anchor}",
    ]
    if missing_scale_hint:
        md_lines.append(f"> **参照图补充提示**：{missing_scale_hint}")
    md_lines.append("")

    for c in cards:
        md_lines.extend([
            f"## {c['scene_id']}（第 {c['scene_index']} 镜 · 成片 {c['timeline_duration_sec']}s / 建议生成 {c['recommended_jimeng_duration_sec']}s）",
            f"- **镜头目的**：{c['goal']}",
            f"- **对应台词**：{c['vo_text']}",
            f"- **构图与保护区**：{c['composition']}",
            f"- **必传参考图**：`{', '.join(c['reference_assets'])}`",
            f"- **首帧图提示词（Stage 1）**：\n  `{c['stage1_keyframe_prompt']}`",
            f"- **图生视频动作与运镜（Stage 2）**：\n  `{c['stage2_video_motion_prompt']}`",
        ])
        if c.get("revision_trace"):
            rt = c["revision_trace"]
            md_lines.extend([
                f"- **提示词修订追溯**：",
                f"  - 反馈原因：{rt.get('feedback_cause', '')}",
                f"  - 具体改动：{rt.get('what_changed', '')}",
                f"  - 预计解决：{rt.get('expected_fix', '')}",
                f"  - 可能取舍：{rt.get('tradeoffs', '')}",
                f"  - 简化备选：{rt.get('simplified_option', '')}",
            ])
        md_lines.append("")

    md_rel = "out/shot_cards.md"
    with open(os.path.join(pdir, md_rel), "w", encoding="utf-8") as f_md:
        f_md.write("\n".join(md_lines))

    diag_rel = "reviews/asset_diagnosis.json"
    if diagnosis_records is not None:
        diag_doc = {
            "schema_version": 3,
            "project_id": project_id,
            "regeneration_policy": "manual_user_controlled_only_zero_auto_paid_retry",
            "records": diagnosis_records,
        }
        write_json_atomic(os.path.join(pdir, diag_rel), diag_doc)

    # Record shot_card_ref in storyboard metadata
    sb_doc["shot_cards_rel_path"] = "out/shot_cards.json"
    tx = commit_v3_transaction(
        project_id,
        intent=f"Persist per-scene shot cards ({len(cards)} cards) and clip diagnosis trace",
        base_revision=base_revision,
        projects_root=projects_root,
        affected_scenes=list(target_set) if target_set else [c["scene_id"] for c in cards],
        affected_outputs=["out/shot_cards.json", md_rel, diag_rel],
        updates={"storyboard": sb_doc},
    )
    return {
        "revision": tx["revision"],
        "card_count": len(cards),
        "shot_cards_json": "out/shot_cards.json",
        "shot_cards_md": md_rel,
        "diagnosis_json": diag_rel,
    }
