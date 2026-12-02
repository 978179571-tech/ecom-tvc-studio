"""Thin Production Remotion Backend Adapter (Section 6.4 & T03).

Implements the minimal backend contract:
  - capabilities()
  - validate(props)
  - render_still(comp_id, props, out_png, frame=0)
  - render_segment(props, start_frame, end_frame, out_mp4, scale=1.0)
  - render_preview(props, out_mp4)
  - render_plate(props, out_mp4)

Includes source-hash bundle caching so multi-keyframe and segmented renders skip redundant Webpack rebuilds
while automatically invalidating whenever any file in `renderer_remotion/src/` changes.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
from typing import Any

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REM_ROOT = os.path.join(REPO_ROOT, "renderer_remotion")
REM_CLI = os.path.join(REM_ROOT, "node_modules", "@remotion", "cli", "remotion-cli.js")
STAGE_DIR = os.path.join(REM_ROOT, "public", "_stage")
BUNDLE_CACHE_ROOT = os.path.join(REM_ROOT, ".bundle_cache")


def _compute_src_hash() -> str:
    h = hashlib.sha256()
    src_dir = os.path.join(REM_ROOT, "src")
    for root, _, files in os.walk(src_dir):
        for fn in sorted(files):
            fp = os.path.join(root, fn)
            rel = os.path.relpath(fp, REM_ROOT).replace("\\", "/")
            h.update(rel.encode("utf-8"))
            h.update(open(fp, "rb").read())
    return h.hexdigest()[:16]


def capabilities() -> dict[str, Any]:
    return {
        "backend": "remotion",
        "version": "4.0.484",
        "ready": os.path.exists(REM_CLI),
        "supports": [
            "validate",
            "render_still",
            "render_segment",
            "render_preview",
            "render_plate",
            "deterministic_frame_seeking",
        ],
        "source_hash": _compute_src_hash() if os.path.isdir(os.path.join(REM_ROOT, "src")) else "",
    }


def stage_public_asset(abs_path: str, stage_subdir: str = "") -> str:
    """Copy a local project asset into `renderer_remotion/public/_stage/...` and return public-relative path."""
    if not os.path.exists(abs_path):
        raise FileNotFoundError(f"待挂载渲染资源不存在: {abs_path}")
    digest8 = hashlib.sha256(open(abs_path, "rb").read()).hexdigest()[:10]
    ext = os.path.splitext(abs_path)[1].lower()
    sub = os.path.join(STAGE_DIR, stage_subdir) if stage_subdir else STAGE_DIR
    os.makedirs(sub, exist_ok=True)
    fn = f"asset_{digest8}{ext}"
    dst = os.path.join(sub, fn)
    if not os.path.exists(dst):
        shutil.copy2(abs_path, dst)
    rel = os.path.relpath(dst, os.path.join(REM_ROOT, "public")).replace("\\", "/")
    return rel


def ensure_bundle() -> tuple[str, str]:
    """Build or reuse content-addressed Webpack bundle for `renderer_remotion/src/index.ts`."""
    src_hash = _compute_src_hash()
    bundle_dir = os.path.join(BUNDLE_CACHE_ROOT, f"bundle_{src_hash}")
    marker = os.path.join(bundle_dir, "index.html")
    if os.path.exists(marker):
        # Refresh public/_stage inside cached bundle so newly staged assets are served immediately
        bundle_public_stage = os.path.join(bundle_dir, "public", "_stage")
        if os.path.isdir(STAGE_DIR):
            os.makedirs(bundle_public_stage, exist_ok=True)
            for root, _, files in os.walk(STAGE_DIR):
                rel_r = os.path.relpath(root, STAGE_DIR)
                dst_r = os.path.join(bundle_public_stage, rel_r) if rel_r != "." else bundle_public_stage
                os.makedirs(dst_r, exist_ok=True)
                for fn in files:
                    s_fp = os.path.join(root, fn)
                    d_fp = os.path.join(dst_r, fn)
                    if not os.path.exists(d_fp):
                        shutil.copy2(s_fp, d_fp)
        return bundle_dir, src_hash

    os.makedirs(BUNDLE_CACHE_ROOT, exist_ok=True)
    cmd = ["node", REM_CLI, "bundle", "src/index.ts", "--out-dir", bundle_dir]
    proc = subprocess.run(
        cmd,
        cwd=REM_ROOT,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
    )
    if proc.returncode != 0 or not os.path.exists(marker):
        raise RuntimeError(f"Remotion bundle 构建失败: {proc.stderr[-800:] or proc.stdout[-800:]}")
    return bundle_dir, src_hash


def _run_remotion_cmd(args: list[str], props: dict[str, Any]) -> float:
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tf:
        json.dump(props, tf, ensure_ascii=False)
        props_file = tf.name
    try:
        t0 = time.perf_counter()
        cmd = ["node", REM_CLI, *args, f"--props={props_file}"]
        proc = subprocess.run(
            cmd,
            cwd=REM_ROOT,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
        elapsed = round(time.perf_counter() - t0, 2)
        if proc.returncode != 0:
            raise RuntimeError(f"Remotion 渲染失败 (exit={proc.returncode}): {proc.stderr[-1000:] or proc.stdout[-1000:]}")
        return elapsed
    finally:
        if os.path.exists(props_file):
            os.remove(props_file)


def validate(props: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []
    if not os.path.exists(REM_CLI):
        errors.append("Remotion CLI 未就绪")
    total_f = int(props.get("totalFrames") or 1)
    if total_f < 1:
        errors.append("totalFrames 必须 >= 1")
    return {"ok": len(errors) == 0, "errors": errors, "source_hash": _compute_src_hash()}


def render_still(comp_id: str, props: dict[str, Any], out_png: str, frame: int = 0) -> dict[str, Any]:
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    bundle_dir, src_hash = ensure_bundle()
    dep_hash = hashlib.sha256((src_hash + json.dumps(props, sort_keys=True, ensure_ascii=False)).encode("utf-8")).hexdigest()[:16]
    elapsed = _run_remotion_cmd(
        ["still", bundle_dir, comp_id, os.path.abspath(out_png), f"--frame={int(frame)}"],
        props,
    )
    return {
        "ok": True,
        "output": os.path.abspath(out_png),
        "dependency_hash": dep_hash,
        "frame_range": [frame, frame + 1],
        "elapsed_sec": elapsed,
    }


def render_segment(
    props: dict[str, Any],
    start_frame: int,
    end_frame: int,
    out_mp4: str,
    *,
    scale: float = 1.0,
    crf: int = 18,
) -> dict[str, Any]:
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    bundle_dir, src_hash = ensure_bundle()
    dep_hash = hashlib.sha256(
        (f"{src_hash}|{start_frame}:{end_frame}|{scale}|{crf}|" + json.dumps(props, sort_keys=True, ensure_ascii=False)).encode("utf-8")
    ).hexdigest()[:16]
    last_inclusive = max(start_frame, end_frame - 1)
    args = [
        "render", bundle_dir, "ProjectTimeline", os.path.abspath(out_mp4),
        "--concurrency=1",
        "--muted",
        f"--frames={start_frame}-{last_inclusive}",
        f"--scale={scale}",
        f"--crf={crf}",
    ]
    elapsed = _run_remotion_cmd(args, props)
    return {
        "ok": True,
        "output": os.path.abspath(out_mp4),
        "dependency_hash": dep_hash,
        "frame_range": [start_frame, end_frame],
        "elapsed_sec": elapsed,
    }


def render_preview(props: dict[str, Any], out_mp4: str, *, low_res: bool = True) -> dict[str, Any]:
    total_f = int(props.get("totalFrames") or 240)
    scale = 0.5 if low_res else 1.0
    crf = 23 if low_res else 18
    return render_segment(props, 0, total_f, out_mp4, scale=scale, crf=crf)


def render_plate(props: dict[str, Any], out_mp4: str) -> dict[str, Any]:
    """Render clean visual plate (no dialogue subtitles, no audio) for Jianying Pro track export."""
    plate_props = dict(props)
    plate_props["plate"] = True
    plate_props["isPlaceholderPreview"] = False
    total_f = int(plate_props.get("totalFrames") or 240)
    return render_segment(plate_props, 0, total_f, out_mp4, scale=1.0, crf=18)
