"""Asset Inspector, Importer, Alpha-Cutout Deriver & Clip Strip Generator (v3, Section 6.2 & T07).

Key rules:
  - Official images keep untouched original copies under `assets/official/`.
  - Tight-trimmed transparent cutouts are stored separately under `assets/derived/` with `derived_from` lineage.
  - Host absolute source paths are saved ONLY inside gitignored `assets/.local_sources.json` (never in tracked JSON).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
from typing import Any

from PIL import Image

from engine.project_store import (
    PROJECTS_ROOT,
    commit_v3_transaction,
    get_project_dir,
    load_v3_bundle,
    write_json_atomic,
)
from engine.renderer import inspect_clip_strip, probe_clip_info


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect_media_path(target_path: str) -> dict[str, Any]:
    """Read-only probe of a file or directory of images/videos/audio."""
    if not os.path.exists(target_path):
        raise FileNotFoundError(f"路径不存在: {target_path}")

    files: list[str] = []
    if os.path.isdir(target_path):
        for fn in sorted(os.listdir(target_path)):
            fp = os.path.join(target_path, fn)
            if os.path.isfile(fp) and not fn.startswith("."):
                files.append(fp)
    else:
        files.append(target_path)

    items: list[dict[str, Any]] = []
    for fp in files:
        fn = os.path.basename(fp)
        ext = os.path.splitext(fn)[1].lower()
        entry: dict[str, Any] = {
            "name": fn,
            "bytes": os.path.getsize(fp),
            "sha256_16": sha256_file(fp)[:16],
            "warnings": [],
        }
        if ext in (".png", ".jpg", ".jpeg", ".webp"):
            entry["kind"] = "image"
            try:
                with Image.open(fp) as im:
                    entry["width"], entry["height"] = im.size
                    entry["mode"] = im.mode
                    entry["has_transparency"] = ("A" in im.mode and im.getchannel("A").getextrema()[0] < 255)
            except Exception as exc:
                entry["kind"] = "corrupt_image"
                entry["warnings"].append(f"图像损坏无法解码: {exc}")
        elif ext in (".mp4", ".mov", ".webm"):
            entry["kind"] = "video"
            try:
                info = probe_clip_info(fp)
                entry.update(info)
                if min(info["width"], info["height"]) < 1080:
                    entry["warnings"].append(
                        f"短边分辨率低于1080P ({info['width']}x{info['height']})，超清导出建议重导1080P或配合锐化边框使用。"
                    )
                if info["duration"] < 3.0:
                    entry["warnings"].append(f"视频时长偏短 ({info['duration']}s < 3.0s)。")
            except Exception as exc:
                entry["kind"] = "corrupt_video"
                entry["warnings"].append(f"视频损坏或流不可读: {exc}")
        elif ext in (".wav", ".mp3", ".m4a", ".ogg"):
            entry["kind"] = "audio"
        else:
            entry["kind"] = "other"
        items.append(entry)

    return {"count": len(items), "items": items}


def import_assets_to_project(
    project_id: str,
    source_paths: list[str],
    *,
    role: str = "imported",
    derive_alpha_trim: bool = True,
    build_video_strips: bool = True,
    base_revision: int | None = None,
    projects_root: str | None = None,
) -> dict[str, Any]:
    root = projects_root or PROJECTS_ROOT
    pdir = get_project_dir(project_id, root=root)
    bundle = load_v3_bundle(project_id, projects_root=root)
    assets_doc = bundle["assets"]
    existing_by_sha = {a.get("sha256"): a for a in assets_doc.get("assets") or [] if a.get("sha256")}

    local_map_path = os.path.join(pdir, "assets", ".local_sources.json")
    local_sources: dict[str, str] = {}
    if os.path.exists(local_map_path):
        try:
            local_sources = json.loads(open(local_map_path, encoding="utf-8").read())
        except Exception:
            local_sources = {}

    expanded: list[str] = []
    for sp in source_paths:
        if not os.path.exists(sp):
            raise FileNotFoundError(f"导入素材不存在: {sp}")
        if os.path.isdir(sp):
            for fn in sorted(os.listdir(sp)):
                fp = os.path.join(sp, fn)
                if os.path.isfile(fp) and not fn.startswith("."):
                    expanded.append(fp)
        else:
            expanded.append(sp)

    added: list[dict[str, Any]] = []
    diagnostics: list[dict[str, Any]] = []
    all_assets: list[dict[str, Any]] = list(assets_doc.get("assets") or [])

    for fp in expanded:
        fn = os.path.basename(fp)
        ext = os.path.splitext(fn)[1].lower()
        if ext not in (".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov", ".webm", ".wav", ".mp3"):
            continue

        digest = sha256_file(fp)
        if digest in existing_by_sha:
            added.append(existing_by_sha[digest])
            continue

        slug = re.sub(r"[^a-zA-Z0-9]+", "_", os.path.splitext(fn)[0]).strip("_").lower()[:24] or "item"
        idx = len(all_assets) + 1
        aid = f"ast_{idx:03d}_{slug}"

        if ext in (".png", ".jpg", ".jpeg", ".webp"):
            sub_folder = "official" if "official" in role or "packshot" in role else "images"
            rel_dst = f"assets/{sub_folder}/{aid}{ext}"
            abs_dst = os.path.join(pdir, rel_dst)
            os.makedirs(os.path.dirname(abs_dst), exist_ok=True)
            shutil.copy2(fp, abs_dst)
            with Image.open(abs_dst) as im:
                w, h = im.size
                has_alpha = ("A" in im.mode and im.getchannel("A").getextrema()[0] < 255)
                item = {
                    "asset_id": aid,
                    "kind": "image",
                    "role": role,
                    "original_filename": fn,
                    "rel_path": rel_dst,
                    "sha256": digest,
                    "width": w,
                    "height": h,
                    "aspect_ratio": round(w / max(1, h), 4),
                    "has_transparency": has_alpha,
                }
                all_assets.append(item)
                added.append(item)
                local_sources[aid] = os.path.abspath(fp)

                if derive_alpha_trim and has_alpha:
                    mask = im.getchannel("A").point(lambda p: 255 if p > 8 else 0)
                    bbox = mask.getbbox()
                    if bbox and bbox != (0, 0, w, h):
                        cropped = im.crop(bbox)
                        cw, ch = cropped.size
                        cut_id = f"{aid}_trim"
                        cut_rel = f"assets/derived/{cut_id}.png"
                        cut_abs = os.path.join(pdir, cut_rel)
                        os.makedirs(os.path.dirname(cut_abs), exist_ok=True)
                        cropped.save(cut_abs, "PNG")
                        cut_item = {
                            "asset_id": cut_id,
                            "kind": "cutout",
                            "role": f"{role}_trimmed",
                            "derived_from": aid,
                            "crop_bbox": list(bbox),
                            "rel_path": cut_rel,
                            "sha256": sha256_file(cut_abs),
                            "width": cw,
                            "height": ch,
                            "aspect_ratio": round(cw / max(1, ch), 4),
                            "has_transparency": True,
                        }
                        all_assets.append(cut_item)
                        added.append(cut_item)

        elif ext in (".mp4", ".mov", ".webm"):
            info = probe_clip_info(fp)
            rel_dst = f"assets/clips/{aid}{ext}"
            abs_dst = os.path.join(pdir, rel_dst)
            os.makedirs(os.path.dirname(abs_dst), exist_ok=True)
            shutil.copy2(fp, abs_dst)
            strip_rel = ""
            if build_video_strips:
                strip_rel = f"out/_inspect/{aid}_strip.jpg"
                strip_abs = os.path.join(pdir, strip_rel)
                os.makedirs(os.path.dirname(strip_abs), exist_ok=True)
                inspect_clip_strip(abs_dst, strip_abs, cols=6, rows=2)

            warns: list[str] = []
            if min(info["width"], info["height"]) < 1080:
                warns.append(f"分辨率为 {info['width']}x{info['height']} (<1080P)")
            item = {
                "asset_id": aid,
                "kind": "video",
                "role": role,
                "original_filename": fn,
                "rel_path": rel_dst,
                "sha256": digest,
                "width": info["width"],
                "height": info["height"],
                "duration_sec": info["duration"],
                "fps": info["fps"],
                "inspect_strip_rel": strip_rel,
                "warnings": warns,
            }
            all_assets.append(item)
            added.append(item)
            diagnostics.append({"asset_id": aid, "filename": fn, "strip_rel": strip_rel, "warnings": warns})
            local_sources[aid] = os.path.abspath(fp)

        else:
            rel_dst = f"assets/audio/{aid}{ext}"
            abs_dst = os.path.join(pdir, rel_dst)
            os.makedirs(os.path.dirname(abs_dst), exist_ok=True)
            shutil.copy2(fp, abs_dst)
            item = {
                "asset_id": aid,
                "kind": "audio",
                "role": role,
                "original_filename": fn,
                "rel_path": rel_dst,
                "sha256": digest,
            }
            all_assets.append(item)
            added.append(item)
            local_sources[aid] = os.path.abspath(fp)

    write_json_atomic(local_map_path, local_sources)

    tx = commit_v3_transaction(
        project_id,
        intent=f"Import {len(added)} asset(s) with role='{role}'",
        base_revision=base_revision,
        projects_root=root,
        updates={"assets": {"schema_version": 3, "assets": all_assets}},
    )
    return {
        "imported_count": len(added),
        "imported_assets": added,
        "video_diagnostics": diagnostics,
        "revision": tx["revision"],
    }
