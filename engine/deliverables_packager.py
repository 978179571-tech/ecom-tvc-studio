"""Final Deliverables Packager & Cross-Artifact Consistency Verifier (T10 & Section 9).

Packages and cross-checks:
  1. 1080x1920 24fps H.264/AAC HD MP4 (`out/final_1080x1920.mp4`)
  2. UTF-8 SRT subtitle file (`out/subtitles.srt`)
  3. Standalone narration WAV (`out/voice_full.wav`) + BGM-free stem (`out/audio_mix_nobgm.wav`)
  4. Portable Jianying Pro draft folder (`out/jianying_export/<draft_name>/`)
  5. Editable v3 source project (`project.json` + sub-documents)
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from typing import Any

from engine.project_store import load_v3_bundle, write_json_atomic


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _probe_media(path: str) -> dict[str, Any]:
    raw = subprocess.check_output([
        "ffprobe", "-v", "error",
        "-count_frames",
        "-show_entries", "stream=codec_type,codec_name,width,height,nb_read_frames,sample_rate,channels:format=duration,size",
        "-of", "json", path,
    ], text=True)
    info = json.loads(raw)
    streams = info.get("streams") or []
    vs = next((s for s in streams if s.get("codec_type") == "video"), {})
    aus = next((s for s in streams if s.get("codec_type") == "audio"), {})
    fmt = info.get("format") or {}
    return {
        "duration_sec": round(float(fmt.get("duration") or 0.0), 4),
        "size_bytes": int(fmt.get("size") or os.path.getsize(path)),
        "video_codec": vs.get("codec_name", ""),
        "width": int(vs.get("width") or 0),
        "height": int(vs.get("height") or 0),
        "frames": int(vs.get("nb_read_frames") or 0),
        "audio_codec": aus.get("codec_name", ""),
        "sample_rate": int(aus.get("sample_rate") or 0),
        "channels": int(aus.get("channels") or 0),
    }


def _verify_srt_utf8(srt_path: str, max_dur_sec: float) -> dict[str, Any]:
    raw_bytes = open(srt_path, "rb").read()
    # Must decode strictly as UTF-8 without BOM issues
    txt = raw_bytes.decode("utf-8")
    blocks = [b.strip() for b in re.split(r"\r?\n\r?\n", txt.strip()) if b.strip()]
    ts_pat = re.compile(r"(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})")

    def _to_sec(h: str, m: str, s: str, ms: str) -> float:
        return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0

    errors: list[str] = []
    prev_end = 0.0
    max_line_len = 0
    for idx, blk in enumerate(blocks, start=1):
        lines = [ln.strip() for ln in blk.splitlines() if ln.strip()]
        if len(lines) < 3:
            errors.append(f"SRT 块 #{idx} 行数不足")
            continue
        m = ts_pat.search(lines[1])
        if not m:
            errors.append(f"SRT 块 #{idx} 时间轴格式非法: {lines[1]}")
            continue
        s_sec = _to_sec(*m.groups()[:4])
        e_sec = _to_sec(*m.groups()[4:])
        if e_sec <= s_sec:
            errors.append(f"SRT 块 #{idx} 结束时间 <= 开始时间")
        if s_sec < prev_end - 0.002:
            errors.append(f"SRT 块 #{idx} 与上一条重叠 ({s_sec:.3f} < {prev_end:.3f})")
        if e_sec > max_dur_sec + 0.25:
            errors.append(f"SRT 块 #{idx} 超出成片总时长 ({e_sec:.3f} > {max_dur_sec:.3f})")
        prev_end = e_sec
        caption = " ".join(lines[2:])
        max_line_len = max(max_line_len, len(caption))

    return {
        "ok": len(errors) == 0 and len(blocks) > 0,
        "encoding": "UTF-8",
        "cue_count": len(blocks),
        "last_cue_end_sec": round(prev_end, 3),
        "max_caption_chars": max_line_len,
        "errors": errors,
    }


def export_final_deliverables(
    project_id: str,
    *,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Copy & verify all final deliverables under `projects/<id>/out/deliverables/` and emit `DELIVERY_MANIFEST.json`."""
    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    pdir = bundle["project_dir"]
    proj = bundle["project"]
    sb_doc = bundle["storyboard"]

    deliv_dir = os.path.join(pdir, "out", "deliverables")
    os.makedirs(deliv_dir, exist_ok=True)

    hd_src = os.path.join(pdir, "out", "final_1080x1920.mp4")
    srt_src = os.path.join(pdir, "out", "subtitles.srt")
    vo_src = os.path.join(pdir, "out", "voice_full.wav")
    nobgm_src = os.path.join(pdir, "out", "audio_mix_nobgm.wav")
    plate_src = os.path.join(pdir, "out", "plate_clean_1080x1920.mp4")

    for req_p, label in (
        (hd_src, "1080x1920 高清成片 (out/final_1080x1920.mp4)"),
        (srt_src, "UTF-8 字幕文件 (out/subtitles.srt)"),
        (vo_src, "独立配音 WAV (out/voice_full.wav)"),
    ):
        if not os.path.exists(req_p):
            raise FileNotFoundError(f"交付前缺少必需产物：{label}")

    slug = project_id
    hd_dst = os.path.join(deliv_dir, f"{slug}_1080x1920_24fps.mp4")
    srt_dst = os.path.join(deliv_dir, f"{slug}_subtitles_utf8.srt")
    vo_dst = os.path.join(deliv_dir, f"{slug}_voiceover_standalone.wav")
    shutil.copy2(hd_src, hd_dst)
    shutil.copy2(srt_src, srt_dst)
    shutil.copy2(vo_src, vo_dst)

    nobgm_dst = ""
    if os.path.exists(nobgm_src):
        nobgm_dst = os.path.join(deliv_dir, f"{slug}_audio_nobgm.wav")
        shutil.copy2(nobgm_src, nobgm_dst)

    hd_probe = _probe_media(hd_dst)
    vo_probe = _probe_media(vo_dst)
    plate_probe = _probe_media(plate_src) if os.path.exists(plate_src) else {}
    expected_f = int(sb_doc.get("total_frames") or 0)
    expected_dur = round(expected_f / float(proj.get("fps") or 24), 4)
    srt_check = _verify_srt_utf8(srt_dst, max_dur_sec=hd_probe["duration_sec"])

    consistency_errors: list[str] = []
    if hd_probe["width"] != int(proj.get("width", 1080)) or hd_probe["height"] != int(proj.get("height", 1920)):
        consistency_errors.append(f"高清 MP4 分辨率不符: {hd_probe['width']}x{hd_probe['height']}")
    if abs(hd_probe["frames"] - expected_f) > 1:
        consistency_errors.append(f"高清 MP4 帧数 ({hd_probe['frames']}) 与时间轴 ({expected_f}) 不一致")
    if abs(vo_probe["duration_sec"] - expected_dur) > 0.08:
        consistency_errors.append(f"独立配音 WAV 时长 ({vo_probe['duration_sec']}s) 与时间轴 ({expected_dur}s) 偏差过大")
    if not srt_check["ok"]:
        consistency_errors.extend(srt_check["errors"])

    # Locate exported Jianying drafts if present
    jy_stage_root = os.path.join(pdir, "out", "jianying_export")
    jy_exports = sorted(os.listdir(jy_stage_root)) if os.path.isdir(jy_stage_root) else []

    manifest = {
        "ok": len(consistency_errors) == 0,
        "project_id": project_id,
        "project_name": proj.get("project_name", project_id),
        "revision": proj.get("revision"),
        "selected_direction_id": proj.get("selected_direction_id"),
        "selected_voice": proj.get("selected_voice"),
        "deliverables": {
            "hd_mp4": {
                "rel_path": os.path.relpath(hd_dst, pdir).replace("\\", "/"),
                "sha256": _sha256_file(hd_dst),
                **hd_probe,
            },
            "utf8_srt": {
                "rel_path": os.path.relpath(srt_dst, pdir).replace("\\", "/"),
                "sha256": _sha256_file(srt_dst),
                **srt_check,
            },
            "standalone_vo_wav": {
                "rel_path": os.path.relpath(vo_dst, pdir).replace("\\", "/"),
                "sha256": _sha256_file(vo_dst),
                **vo_probe,
            },
            "clean_plate_mp4": plate_probe,
            "jianying_portable_drafts": [f"out/jianying_export/{d}" for d in jy_exports],
        },
        "consistency_errors": consistency_errors,
        "platform_spec_note": "9:16 (1080x1920) · 24fps · H.264/AAC · ~35s 为本项目制作验收规格，正式投放前请结合投放位最新后台规范复核。",
    }
    manifest_rel = "out/deliverables/DELIVERY_MANIFEST.json"
    write_json_atomic(os.path.join(pdir, manifest_rel), manifest)
    return manifest
