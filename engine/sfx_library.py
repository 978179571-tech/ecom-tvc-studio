"""Free, reproducible local SFX library manager for ecom-tvc-studio.

Downloads verified free audio assets (Mixkit Free SFX License), computes SHA-256
dedup hashes, transcodes to clean 48kHz stereo PCM WAV, measures active signal
bounds, perceptual sync anchor (onset vs energy peak), and EBU R128 loudness /
true-peak metrics, and persists traceable metadata in `sfx_library/manifest.json`.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import urllib.request
import wave
from typing import Any

import numpy as np

LIB_SR = 48000
MANIFEST_VERSION = 1

MIXKIT_LICENSE_NAME = "Mixkit Sound Effects Free License"
MIXKIT_LICENSE_URL = "https://mixkit.co/license/#sfxFree"

# Curated 19-asset starter library covering all 6 required categories with
# multiple style/texture candidates for anti-repetition and feedback adaptation.
CURATED_CATALOG: list[dict[str, Any]] = [
    # --- 1. transition (轻转场) ---
    {
        "id": "tr_air_whoosh",
        "title": "Air woosh",
        "category": "transition",
        "tags": ["whoosh", "air", "soft", "organic", "clean", "chapter", "slide"],
        "texture": "soft",
        "intensity": "low",
        "anchor_mode": "peak",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/whoosh/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/1489/1489-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    {
        "id": "tr_fast_clean",
        "title": "Fast whoosh transition",
        "category": "transition",
        "tags": ["whoosh", "fast", "clean", "neutral", "cut", "whip_zoom"],
        "texture": "clean",
        "intensity": "medium",
        "anchor_mode": "peak",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/whoosh/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/1490/1490-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    {
        "id": "tr_cinematic_whoosh",
        "title": "Cinematic whoosh fast transition",
        "category": "transition",
        "tags": ["whoosh", "cinematic", "modern", "chapter", "whip_zoom"],
        "texture": "warm",
        "intensity": "medium",
        "anchor_mode": "peak",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/whoosh/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/1492/1492-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    {
        "id": "tr_sparkle_reveal",
        "title": "Magic sparkle whoosh",
        "category": "transition",
        "tags": ["whoosh", "reveal", "bright", "optical_flash", "product_reveal", "warm"],
        "texture": "bright",
        "intensity": "medium",
        "anchor_mode": "peak",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/whoosh/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/2350/2350-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    # --- 2. text_card (文字与卡片) ---
    {
        "id": "tc_dry_pop",
        "title": "Dry pop up notification alert",
        "category": "text_card",
        "tags": ["pop", "dry", "organic", "subtle", "card", "subtitle", "clean"],
        "texture": "organic",
        "intensity": "low",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/pop/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/2356/2356-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    {
        "id": "tc_explainer_pop",
        "title": "Explainer video pops whoosh light pop",
        "category": "text_card",
        "tags": ["pop", "explainer", "soft", "clean", "card", "list", "cta"],
        "texture": "soft",
        "intensity": "low",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/pop/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/3005/3005-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    {
        "id": "tc_bubble_pop",
        "title": "Bubble pop up alert notification",
        "category": "text_card",
        "tags": ["pop", "bubble", "warm", "friendly", "card", "cta", "badge"],
        "texture": "warm",
        "intensity": "medium",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/pop/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/2357/2357-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    {
        "id": "tc_long_pop",
        "title": "Long pop",
        "category": "text_card",
        "tags": ["pop", "crisp", "card", "electronic", "badge"],
        "texture": "crisp",
        "intensity": "medium",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/pop/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/2358/2358-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    # --- 3. emphasis (重点强调) ---
    {
        "id": "em_soft_bell",
        "title": "Bell notification",
        "category": "emphasis",
        "tags": ["bell", "warm", "clear", "proof", "conclusion", "number", "organic"],
        "texture": "warm",
        "intensity": "medium",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/notification/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/933/933-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    {
        "id": "em_interface_start",
        "title": "Software interface start",
        "category": "emphasis",
        "tags": ["clean", "modern", "soft", "data", "number", "highlight"],
        "texture": "soft",
        "intensity": "low",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/notification/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/2574/2574-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    {
        "id": "em_correct_tone",
        "title": "Correct answer tone",
        "category": "emphasis",
        "tags": ["bright", "tone", "electronic", "game", "conclusion", "proof"],
        "texture": "bright",
        "intensity": "medium",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/notification/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/2870/2870-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    {
        "id": "em_heartbeat_tension",
        "title": "Cinematic mystery heartbeat transition",
        "category": "emphasis",
        "tags": ["heartbeat", "low", "organic", "tension", "pain_hook", "cinematic"],
        "texture": "warm",
        "intensity": "medium",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/ambience/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/492/492-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    # --- 4. action (真实动作) ---
    {
        "id": "ac_paper_slide",
        "title": "Paper slide",
        "category": "action",
        "tags": ["paper", "box", "slide", "organic", "foley", "packaging"],
        "texture": "organic",
        "intensity": "low",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/paper/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/1530/1530-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    {
        "id": "ac_page_turn",
        "title": "Page turn single",
        "category": "action",
        "tags": ["page", "book", "paper", "flip", "organic", "foley", "soft"],
        "texture": "organic",
        "intensity": "low",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/paper/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/1104/1104-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    {
        "id": "ac_water_pour",
        "title": "Pouring water in a glass",
        "category": "action",
        "tags": ["water", "pour", "glass", "drink", "organic", "foley"],
        "texture": "organic",
        "intensity": "low",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/water/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/2826/2826-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    # --- 5. ambience (氛围) ---
    {
        "id": "am_morning_birds",
        "title": "Morning birds",
        "category": "ambience",
        "tags": ["nature", "morning", "warm", "organic", "wellness", "outdoor"],
        "texture": "organic",
        "intensity": "low",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/ambience/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/2472/2472-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    {
        "id": "am_light_rain",
        "title": "Light rain loop",
        "category": "ambience",
        "tags": ["rain", "calm", "soft", "organic", "indoor", "bed"],
        "texture": "soft",
        "intensity": "low",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/ambience/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/2393/2393-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    # --- 6. ending (收尾) ---
    {
        "id": "en_relaxing_chime",
        "title": "Relaxing bell chime",
        "category": "ending",
        "tags": ["chime", "bell", "warm", "soft", "organic", "finale", "outro"],
        "texture": "soft",
        "intensity": "low",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/bell/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/3109/3109-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
    {
        "id": "en_uplifting_bells",
        "title": "Uplifting bells notification",
        "category": "ending",
        "tags": ["bells", "uplifting", "bright", "warm", "finale", "outro", "cta"],
        "texture": "warm",
        "intensity": "medium",
        "anchor_mode": "onset",
        "source_site": "Mixkit",
        "source_page": "https://mixkit.co/free-sound-effects/bell/",
        "download_url": "https://assets.mixkit.co/active_storage/sfx/938/938-preview.mp3",
        "author": "Mixkit",
        "license_name": MIXKIT_LICENSE_NAME,
        "license_url": MIXKIT_LICENSE_URL,
        "commercial_ok": True,
        "attribution_required": False,
        "license_status": "verified_free_commercial_no_redistribution",
    },
]


def library_root(repo_root: str) -> str:
    return os.path.join(repo_root, "sfx_library")


def manifest_path(repo_root: str) -> str:
    return os.path.join(library_root(repo_root), "manifest.json")


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _measure_ebur128(wav_path: str) -> tuple[float | None, float | None]:
    """Measure integrated loudness (LUFS) and true peak (dBTP) via FFmpeg ebur128."""
    proc = subprocess.run(
        ["ffmpeg", "-nostats", "-i", wav_path, "-af", "ebur128=peak=true", "-f", "null", "-"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        errors="ignore",
    )
    txt = proc.stderr
    lufs = None
    tp = None
    m_i = re.findall(r"I:\s*(-?[0-9]+(?:\.[0-9]+)?)\s*LUFS", txt)
    if m_i:
        lufs = round(float(m_i[-1]), 2)
    m_tp = re.findall(r"Peak:\s*(-?[0-9]+(?:\.[0-9]+)?)\s*dBFS", txt)
    if m_tp:
        tp = round(float(m_tp[-1]), 2)
    return lufs, tp


def analyze_wav_signal(wav_path: str, anchor_mode: str = "onset") -> dict[str, Any]:
    """Compute duration, active sound bounds, perceptual sync anchor, and peak/LUFS."""
    with wave.open(wav_path, "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        mono = arr.reshape(-1, ch).mean(axis=1)
    else:
        mono = arr
    dur = len(mono) / float(sr) if sr > 0 else 0.0
    peak_lin = float(np.max(np.abs(mono))) if len(mono) else 0.0
    peak_dbfs = round(20.0 * np.log10(max(peak_lin, 1e-6)), 2)

    # 10ms RMS envelope for active bounds & anchor detection
    win = max(1, int(sr * 0.01))
    n_win = max(1, len(mono) // win)
    trimmed = mono[: n_win * win].reshape(n_win, win)
    env = np.sqrt(np.mean(trimmed ** 2, axis=1))
    env_max = float(np.max(env)) if len(env) else 0.0

    # Active region: >= 2.5% of peak RMS (-32 dB relative)
    thresh = max(env_max * 0.025, 0.002)
    active_idx = np.where(env >= thresh)[0]
    if len(active_idx) > 0:
        active_start = round(max(0.0, (int(active_idx[0]) * win) / sr - 0.01), 3)
        active_end = round(min(dur, ((int(active_idx[-1]) + 1) * win) / sr + 0.04), 3)
    else:
        active_start, active_end = 0.0, round(dur, 3)

    if anchor_mode == "peak" and len(env) > 0:
        # Whoosh / sweep: align to perceptual energy peak
        pk_win = int(np.argmax(env))
        sync_anchor = round((pk_win * win + win * 0.5) / sr, 3)
    else:
        # Impact / pop / bell / foley: align to crisp onset (first crossing of 22% peak RMS)
        onset_idx = np.where(env >= max(env_max * 0.22, 0.005))[0]
        if len(onset_idx) > 0:
            sync_anchor = round((int(onset_idx[0]) * win) / sr, 3)
        else:
            sync_anchor = active_start

    lufs, tp = _measure_ebur128(wav_path)
    return {
        "duration": round(dur, 3),
        "active_start": active_start,
        "active_end": active_end,
        "sync_anchor": round(max(active_start, min(active_end, sync_anchor)), 3),
        "loudness_lufs": lufs,
        "true_peak_dbtp": tp if tp is not None else peak_dbfs,
        "sample_rate": sr,
        "channels": ch,
    }


def _download_file(url: str, dst_path: str, timeout: int = 20) -> None:
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    if len(data) < 1024:
        raise RuntimeError(f"Downloaded payload too small ({len(data)} bytes) from {url}")
    with open(dst_path, "wb") as f:
        f.write(data)


def _transcode_to_wav(src_path: str, dst_wav: str) -> None:
    os.makedirs(os.path.dirname(dst_wav), exist_ok=True)
    subprocess.check_call([
        "ffmpeg", "-y", "-v", "error",
        "-i", src_path,
        "-ac", "2", "-ar", str(LIB_SR), "-c:a", "pcm_s16le",
        dst_wav,
    ])


def sync_sfx_library(repo_root: str, force: bool = False) -> dict[str, Any]:
    """Download/rebuild curated free local SFX library and write verified manifest.json."""
    root = library_root(repo_root)
    raw_dir = os.path.join(root, "raw")
    proc_dir = os.path.join(root, "processed")
    os.makedirs(raw_dir, exist_ok=True)
    os.makedirs(proc_dir, exist_ok=True)

    today = dt.date.today().isoformat()
    assets_out: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    seen_hashes: dict[str, str] = {}

    for item in CURATED_CATALOG:
        aid = item["id"]
        ext = os.path.splitext(item["download_url"].split("?")[0])[1] or ".mp3"
        raw_rel = f"sfx_library/raw/{aid}{ext}"
        proc_rel = f"sfx_library/processed/{aid}.wav"
        raw_abs = os.path.join(repo_root, raw_rel)
        proc_abs = os.path.join(repo_root, proc_rel)

        try:
            if force or not (os.path.exists(raw_abs) and os.path.getsize(raw_abs) > 1024):
                _download_file(item["download_url"], raw_abs)
            if force or not (os.path.exists(proc_abs) and os.path.getsize(proc_abs) > 1024):
                _transcode_to_wav(raw_abs, proc_abs)

            raw_hash = _sha256_file(raw_abs)
            if raw_hash in seen_hashes:
                failures.append({"id": aid, "error": f"duplicate hash of {seen_hashes[raw_hash]}"})
                continue
            seen_hashes[raw_hash] = aid

            sig = analyze_wav_signal(proc_abs, anchor_mode=item.get("anchor_mode", "onset"))
            if sig["duration"] < 0.05:
                raise RuntimeError(f"Decoded audio too short: {sig['duration']}s")

            rec = {
                **item,
                "raw_path": raw_rel,
                "processed_path": proc_rel,
                "sha256": raw_hash,
                "acquired_date": today,
                **sig,
            }
            assets_out.append(rec)
        except Exception as exc:
            failures.append({"id": aid, "url": item["download_url"], "error": str(exc)})

    manifest = {
        "version": MANIFEST_VERSION,
        "updated_at": today,
        "redistribution_note": (
            "Raw and processed audio files are stored locally under gitignored folders. "
            "Use `cli.py sfx-sync` to rebuild from this manifest in compliance with each source license."
        ),
        "asset_count": len(assets_out),
        "failed_count": len(failures),
        "assets": assets_out,
        "failures": failures,
    }
    mp = manifest_path(repo_root)
    with open(mp, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    return manifest


def load_sfx_library(repo_root: str) -> dict[str, Any]:
    """Load local SFX manifest offline and verify which assets exist on disk."""
    mp = manifest_path(repo_root)
    if not os.path.exists(mp):
        return {"ok": False, "reason": "manifest_missing", "assets": [], "available_count": 0}
    with open(mp, "r", encoding="utf-8") as f:
        data = json.load(f)
    verified: list[dict[str, Any]] = []
    missing_ids: list[str] = []
    for rec in data.get("assets") or []:
        if not rec.get("commercial_ok") or not str(rec.get("license_status", "")).startswith("verified"):
            continue
        proc_abs = os.path.join(repo_root, rec.get("processed_path", ""))
        if os.path.exists(proc_abs) and os.path.getsize(proc_abs) > 1024:
            r_copy = dict(rec)
            r_copy["abs_path"] = proc_abs
            verified.append(r_copy)
        else:
            missing_ids.append(rec.get("id", "unknown"))
    return {
        "ok": len(verified) > 0,
        "manifest_path": mp,
        "assets": verified,
        "available_count": len(verified),
        "missing_ids": missing_ids,
    }
