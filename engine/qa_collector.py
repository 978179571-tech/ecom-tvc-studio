"""Automated QA Collector: Continuity, Out-of-Bounds Seek, Black-Frame Candidates,
9-Scene Overview Sheet, and Cut-Boundary Transition Contact Sheet (T08 & Section 9).

Important rule (T08):
  - Dark/black frames are reported as `black_frame_candidates` with scene & theme context,
    NEVER blindly failed as errors (since dark theater directions or intentional fades can be dark).
"""

from __future__ import annotations

import json
import math
import os
import subprocess
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from engine.project_store import load_v3_bundle, write_json_atomic
from engine.validator import validate_v3_project


def _load_cn_font(size: int) -> Any:
    for p in (
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
    ):
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _extract_rgb_frame(video_path: str, time_sec: float) -> Image.Image:
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error",
        "-ss", f"{max(0.0, time_sec):.4f}",
        "-i", video_path,
        "-frames:v", "1",
        "-f", "image2pipe", "-vcodec", "png", "-",
    ])
    from io import BytesIO
    return Image.open(BytesIO(raw)).convert("RGB")


def collect_project_review_qa(
    project_id: str,
    *,
    video_rel_path: str = "out/g2_complete_lowres.mp4",
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Run structural, asset-seek, continuity, black-frame candidate, 3x3 scene sheet,
    and cut-transition boundary sheet checks on a rendered project video.
    """
    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    pdir = bundle["project_dir"]
    proj = bundle["project"]
    sb_doc = bundle["storyboard"]
    assets_by_id = {str(a["asset_id"]): a for a in (bundle["assets"].get("assets") or []) if a.get("asset_id")}

    val_rep = validate_v3_project(pdir)
    errors: list[dict[str, Any]] = list(val_rep.get("errors") or [])
    warnings: list[dict[str, Any]] = list(val_rep.get("warnings") or [])

    fps = int(proj.get("fps") or 24)
    expected_frames = int(sb_doc.get("total_frames") or 0)
    scenes = sb_doc.get("scenes") or []

    # 1. Check clip seek out-of-bounds (`clip_trim_start_frames + scene_dur_frames > clip_frames`)
    seek_checks: list[dict[str, Any]] = []
    for sc in scenes:
        sid = str(sc["scene_id"])
        aid = str(sc.get("asset_id") or "").strip()
        if not aid or aid not in assets_by_id:
            continue
        ast = assets_by_id[aid]
        if ast.get("kind") != "video":
            continue
        clip_dur_s = float(ast.get("duration_sec") or 0.0)
        clip_frames_avail = int(round(clip_dur_s * fps))
        trim_f = int(sc.get("clip_trim_start_frames") or 0)
        need_f = int(sc["end_frame"]) - int(sc["start_frame"])
        loop_f = sc.get("clip_loop_frames")
        out_of_bounds = (loop_f is None) and (trim_f + need_f > clip_frames_avail + 2)
        seek_checks.append({
            "scene_id": sid,
            "asset_id": aid,
            "trim_start_frames": trim_f,
            "needed_frames": need_f,
            "available_frames": clip_frames_avail,
            "out_of_bounds": out_of_bounds,
        })
        if out_of_bounds:
            warnings.append({
                "code": "CLIP_SEEK_EXCEEDS_DURATION",
                "scene_id": sid,
                "asset_id": aid,
                "message": f"镜头 {sid} 请求播放帧区间 [{trim_f}, {trim_f + need_f}) 超出素材总帧数 {clip_frames_avail}",
            })

    video_abs = os.path.join(pdir, video_rel_path)
    if not os.path.exists(video_abs):
        return {
            "ok": False,
            "errors": errors + [{"code": "VIDEO_NOT_FOUND", "message": f"待检成片不存在: {video_rel_path}"}],
            "warnings": warnings,
        }

    # 2. Probe actual video frame count, dimensions, audio stream & duration continuity
    probe_raw = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-count_frames",
        "-show_entries", "stream=codec_type,codec_name,width,height,nb_read_frames,sample_rate:format=duration",
        "-of", "json", video_abs,
    ], text=True)
    pinfo = json.loads(probe_raw)
    v_stream = next((s for s in (pinfo.get("streams") or []) if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in (pinfo.get("streams") or []) if s.get("codec_type") == "audio"), None)

    actual_frames = int(v_stream.get("nb_read_frames") or 0)
    actual_w = int(v_stream.get("width") or 0)
    actual_h = int(v_stream.get("height") or 0)
    actual_dur = round(float((pinfo.get("format") or {}).get("duration") or 0.0), 4)

    if abs(actual_frames - expected_frames) > 1:
        errors.append({
            "code": "FRAME_COUNT_MISMATCH",
            "expected_frames": expected_frames,
            "actual_frames": actual_frames,
            "message": f"输出视频实际总帧数 ({actual_frames}) 与编译时间轴 ({expected_frames}) 不一致",
        })

    # 3. Scan luma across all frames at 120x214 thumbnail scale to detect candidate black frames honestly
    thumb_w, thumb_h = 90, 160
    luma_raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", video_abs,
        "-vf", f"scale={thumb_w}:{thumb_h}",
        "-f", "rawvideo", "-pix_fmt", "gray", "-",
    ])
    gray_frames = np.frombuffer(luma_raw, dtype=np.uint8).reshape(-1, thumb_h, thumb_w)
    frame_means = gray_frames.mean(axis=(1, 2))
    black_candidates: list[dict[str, Any]] = []
    direction_id = str(proj.get("selected_direction_id") or "dir_editorial")
    for f_idx, mean_val in enumerate(frame_means):
        if float(mean_val) < 14.0:
            sc_hit = next(
                (s["scene_id"] for s in scenes if int(s["start_frame"]) <= f_idx < int(s["end_frame"])),
                "unknown",
            )
            black_candidates.append({
                "frame": int(f_idx),
                "time_sec": round(f_idx / float(fps), 3),
                "scene_id": sc_hit,
                "mean_luma_0_255": round(float(mean_val), 2),
                "note": "暗场方向或转场黑帧候选（供人工核对，不机械判失败）" if direction_id == "dir_infrared_theater" else "低亮度帧候选，请人工核对是否为意外黑场",
            })

    # 4. Build 9-scene midpoint 3x3 overview board (`out/preview_9x16.jpg`)
    cols = 3
    rows = max(1, int(math.ceil(len(scenes) / float(cols))))
    cw, ch, pad, hdr = 360, 640, 20, 68
    sheet_w = pad + cols * (cw + pad)
    sheet_h = hdr + pad + rows * (ch + pad)
    scene_sheet = Image.new("RGB", (sheet_w, sheet_h), (24, 18, 20))
    draw_s = ImageDraw.Draw(scene_sheet)
    f_title = _load_cn_font(26)
    f_tag = _load_cn_font(20)
    draw_s.text(
        (pad, 18),
        f"{proj.get('project_name', project_id)} · 分镜中点质检九宫格 (rev {proj.get('revision')} · {actual_w}x{actual_h} · {actual_frames}f)",
        fill=(255, 240, 232),
        font=f_title,
    )

    for idx, sc in enumerate(scenes):
        r_i = idx // cols
        c_i = idx % cols
        mid_f = (int(sc["start_frame"]) + int(sc["end_frame"])) // 2
        img = _extract_rgb_frame(video_abs, mid_f / float(fps)).resize((cw, ch), Image.Resampling.LANCZOS)
        x0 = pad + c_i * (cw + pad)
        y0 = hdr + pad + r_i * (ch + pad)
        scene_sheet.paste(img, (x0, y0))
        draw_s.rectangle([x0 + 10, y0 + 10, x0 + 235, y0 + 46], fill=(18, 10, 14))
        draw_s.text(
            (x0 + 18, y0 + 14),
            f"{sc['scene_id']} · f={mid_f} ({mid_f / fps:.1f}s)",
            fill=(255, 224, 150),
            font=f_tag,
        )

    scene_sheet_rel = "out/preview_9x16.jpg"
    scene_sheet.save(os.path.join(pdir, scene_sheet_rel), quality=92)

    # 5. Build Cut-Boundary Transition Contact Sheet (`out/preview_transitions_9x16.jpg`: [cut-2f, cut, cut+3f])
    cuts = scenes[1:]
    tw, th = 252, 448
    t_cols = 3
    t_rows = max(1, len(cuts))
    ts_w = pad + t_cols * (tw + pad)
    ts_h = hdr + pad + t_rows * (th + pad)
    trans_sheet = Image.new("RGB", (ts_w, ts_h), (24, 18, 20))
    draw_t = ImageDraw.Draw(trans_sheet)
    draw_t.text(
        (pad, 18),
        f"镜头切点与暖光转场边界核验 (每行: 切点前2帧 / 切点首帧 / 切入后4帧)",
        fill=(255, 240, 232),
        font=f_title,
    )
    for r_i, sc in enumerate(cuts):
        cut_f = int(sc["start_frame"])
        prev_sid = scenes[r_i]["scene_id"]
        cur_sid = sc["scene_id"]
        sample_fs = [max(0, cut_f - 2), cut_f, min(actual_frames - 1, cut_f + 4)]
        labels = [f"{prev_sid} 尾 ({sample_fs[0]}f)", f"{cur_sid} 首 ({sample_fs[1]}f)", f"{cur_sid} +4f ({sample_fs[2]}f)"]
        for c_i, (sf_idx, lb) in enumerate(zip(sample_fs, labels)):
            im = _extract_rgb_frame(video_abs, sf_idx / float(fps)).resize((tw, th), Image.Resampling.LANCZOS)
            x0 = pad + c_i * (tw + pad)
            y0 = hdr + pad + r_i * (th + pad)
            trans_sheet.paste(im, (x0, y0))
            draw_t.rectangle([x0 + 8, y0 + 8, x0 + 225, y0 + 40], fill=(18, 10, 14))
            draw_t.text((x0 + 14, y0 + 11), lb, fill=(255, 224, 150), font=f_tag)

    trans_sheet_rel = "out/preview_transitions_9x16.jpg"
    trans_sheet.save(os.path.join(pdir, trans_sheet_rel), quality=90)

    qa_doc = {
        "ok": len(errors) == 0,
        "project_id": project_id,
        "revision": proj.get("revision"),
        "inspected_video_rel": video_rel_path,
        "video_probe": {
            "width": actual_w,
            "height": actual_h,
            "expected_frames": expected_frames,
            "actual_frames": actual_frames,
            "duration_sec": actual_dur,
            "has_audio_stream": a_stream is not None,
            "audio_sample_rate": int(a_stream.get("sample_rate") or 0) if a_stream else 0,
        },
        "seek_checks": seek_checks,
        "black_frame_candidates": black_candidates,
        "scene_overview_sheet": scene_sheet_rel,
        "transition_boundary_sheet": trans_sheet_rel,
        "errors": errors,
        "warnings": warnings,
        "subjective_review_pending": [
            "人物面部微表情与手部揭贴自然度需人工看片确认",
            "晓伊配音呼吸感、BGM 温度与拟音协调度需人工试听确认",
        ],
    }
    write_json_atomic(os.path.join(pdir, "reviews", "qa_report.json"), qa_doc)
    return qa_doc
