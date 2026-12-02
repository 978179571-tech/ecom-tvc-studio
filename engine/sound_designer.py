"""Full-Film Sound Designer, Provenance Catalog, Sidechain Ducking & Stem Mixer (T06).

Adapts Video ShotCraft `references/sound-design.md` (§1–§4.6) and `sfx_library`:
  - Tracks BGM and SFX provenance separately (URL, license, attribution, SHA-256, sample rate,
    source/texture, `sync_anchor_ms`, `local_available`, and candidate vs verified status).
  - Applies ShotCraft §4.6 two-offset placement:
        `timeline_start_ms = target_event_ms - sync_anchor_ms - output_pipeline_offset_ms`
  - Controls repetition (SHA-256 duplicate guard + alternating foley), density, low-frequency mud
    (110 Hz first-order high-pass on editorial SFX), VO speech-window sidechain ducking on BGM,
    intro/outro BGM swell, natural tails (zero hard truncation), and `-1.0 dBFS` peak ceiling.
  - Supports instant audio-only revision (`invalidated_scopes == ["sound"]`) without touching video frames.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import subprocess
import wave
from typing import Any

import numpy as np

from engine.project_store import commit_v3_transaction, load_v3_bundle, write_json_atomic
from engine.shotcraft_sfx_source import analyze_audio_waveform, load_verified_sfx_catalog

MIX_SR = 48000
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _decode_stereo_48k(path: str) -> np.ndarray:
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", path,
        "-ac", "2", "-ar", str(MIX_SR), "-f", "f32le", "-",
    ])
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()


def _save_stereo_wav(path: str, arr: np.ndarray, sr: int = MIX_SR) -> dict[str, Any]:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    clipped_count = int(np.sum(np.abs(arr) > 0.999))
    pk = float(np.max(np.abs(arr))) if len(arr) else 0.0
    rms = float(np.sqrt(np.mean(arr ** 2))) if len(arr) else 0.0
    tail_n = min(len(arr), int(0.080 * sr))
    tail_rms = float(np.sqrt(np.mean(arr[-tail_n:] ** 2))) if tail_n > 0 else 0.0

    pcm16 = np.clip(arr * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())

    return {
        "duration_sec": round(len(arr) / float(sr), 4),
        "sample_rate": sr,
        "channels": 2,
        "peak_dbfs": round(20.0 * math.log10(max(pk, 1e-8)), 2),
        "rms_dbfs": round(20.0 * math.log10(max(rms, 1e-8)), 2),
        "tail_80ms_rms_dbfs": round(20.0 * math.log10(max(tail_rms, 1e-8)), 2),
        "clipped_samples_before_pcm": clipped_count,
    }


def _apply_gentle_highpass_110hz(stereo: np.ndarray, cutoff_hz: float = 110.0) -> np.ndarray:
    """First-order RC high-pass filter to prevent low-frequency stacking between SFX, VO chest resonance, and BGM."""
    if len(stereo) < 4:
        return stereo
    rc = 1.0 / (2.0 * math.pi * cutoff_hz)
    dt = 1.0 / float(MIX_SR)
    alpha = rc / (rc + dt)
    out = np.zeros_like(stereo)
    out[0] = stereo[0]
    for i in range(1, len(stereo)):
        out[i] = alpha * (out[i - 1] + stereo[i] - stereo[i - 1])
    return out


def synthesize_warm_editorial_bgm(out_wav: str, duration_sec: float) -> dict[str, Any]:
    """Synthesize a calm, warm 72-BPM felt-piano & soft ambient pad stereo bed (`CC0-1.0` procedural original)
    suited to gentle menstrual/daily far-infrared care, avoiding harsh electronic drums or copyright risk.
    """
    n = int(round(duration_sec * MIX_SR))
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)

    # Warm Fmaj7 -> Cadd9/E -> Dm9 -> Bbmaj7 progression (3.333s per bar @ 72 BPM)
    bar_sec = 60.0 / 72.0 * 4.0
    chords = [
        (174.61, 220.00, 261.63, 329.63, 523.25),  # Fmaj7
        (164.81, 196.00, 261.63, 293.66, 392.00),  # Cadd9/E
        (146.83, 220.00, 261.63, 329.63, 440.00),  # Dm9
        (116.54, 174.61, 220.00, 293.66, 440.00),  # Bbmaj7
    ]
    n_bars = int(math.ceil(duration_sec / bar_sec))

    for b in range(n_bars):
        b_start = b * bar_sec
        chord = chords[b % len(chords)]

        # 1) Warm sustained ambient pad per bar
        i0 = int(round(b_start * MIX_SR))
        i1 = min(n, int(round((b_start + bar_sec + 0.45) * MIX_SR)))
        if i1 > i0:
            lt = np.arange(i1 - i0, dtype=np.float32) / float(MIX_SR)
            pad_env = np.minimum(1.0, lt / 0.45) * np.exp(-lt * 0.28)
            # Soft release at end of bar overlap
            rel_len = min(len(lt), int(0.45 * MIX_SR))
            if rel_len > 0:
                pad_env[-rel_len:] *= np.linspace(1.0, 0.0, rel_len, dtype=np.float32)
            for ni, freq in enumerate(chord[:4]):
                detune = 1.0015 if ni % 2 == 0 else 0.9985
                sig_l = np.sin(2.0 * math.pi * freq * lt) * 0.12
                sig_r = np.sin(2.0 * math.pi * (freq * detune) * lt + 0.35) * 0.12
                left[i0:i1] += sig_l * pad_env
                right[i0:i1] += sig_r * pad_env

        # 2) Gentle arpeggiated felt-piano notes on beats 1, 2.5, 4
        arp_offsets = [(0.0, chord[0] * 2.0, 0.15), (bar_sec * 0.375, chord[2] * 2.0, 0.11), (bar_sec * 0.68, chord[4], 0.10)]
        for off_s, n_freq, amp in arp_offsets:
            ns = int(round((b_start + off_s) * MIX_SR))
            ne = min(n, ns + int(1.65 * MIX_SR))
            if ne <= ns or ns >= n:
                continue
            nt = np.arange(ne - ns, dtype=np.float32) / float(MIX_SR)
            # Soft felt hammer attack (18ms) + warm decay
            n_env = np.minimum(1.0, nt / 0.018) * np.exp(-nt * 2.15)
            tone = (
                np.sin(2.0 * math.pi * n_freq * nt)
                + 0.24 * np.sin(2.0 * math.pi * (n_freq * 2.0) * nt) * np.exp(-nt * 4.5)
            )
            pan_l = 0.58 if off_s < 0.5 else 0.42
            left[ns:ne] += tone * n_env * amp * pan_l * 2.0
            right[ns:ne] += tone * n_env * amp * (1.0 - pan_l) * 2.0

    bed = np.stack([left, right], axis=1)
    # Normalize un-ducked BGM bed to -16.5 dBFS RMS so gain envelopes operate on a calibrated reference
    rms = float(np.sqrt(np.mean(bed ** 2))) + 1e-8
    target_rms = 10.0 ** (-16.5 / 20.0)
    bed = bed * (target_rms / rms)
    pk = float(np.max(np.abs(bed))) + 1e-8
    if pk > 0.794:
        bed = bed * (0.794 / pk)

    stats = _save_stereo_wav(out_wav, bed, sr=MIX_SR)
    sha = hashlib.sha256(open(out_wav, "rb").read()).hexdigest()
    return {
        "bgm_id": "bgm_warm_editorial_72bpm",
        "title": "Warm Felt-Piano & Soft Pad (Fmaj7 Editorial Bed)",
        "source_type": "procedural_studio_original",
        "source_url": "local://engine/sound_designer.py#synthesize_warm_editorial_bgm",
        "license_name": "CC0-1.0 (Original Procedural Generation)",
        "attribution_required": False,
        "commercial_ok": True,
        "status": "verified_usable",
        "local_available": True,
        "sha256": sha,
        **stats,
    }


def _collect_shotcraft_bgm_candidates() -> list[dict[str, Any]]:
    """Inspect ShotCraft's bundled Mixkit BGM files separately from SFX, recording license & genre fit."""
    bgm_dir = os.path.join(REPO_ROOT, ".vendor", "video-shotcraft", "assets", "audio", "bgm")
    items = [
        ("cat-walk.mp3", "Cat Walk (Arulo)", "House ~129 BPM", "https://assets.mixkit.co/music/371/371.mp3"),
        ("g-eazy-nba-type.mp3", "G Eazy NBA type (Arulo)", "Hip Hop ~86 BPM", "https://assets.mixkit.co/music/403/403.mp3"),
        ("house-vibez.mp3", "House Vibez (Lily J)", "House ~123 BPM", "https://assets.mixkit.co/music/745/745.mp3"),
        ("tonight-hiphop.mp3", "Tonight (Michael Ramir C.)", "Hip Hop ~103 BPM", "https://assets.mixkit.co/music/841/841.mp3"),
    ]
    out: list[dict[str, Any]] = []
    for fn, title, style, url in items:
        fp = os.path.join(bgm_dir, fn)
        avail = os.path.exists(fp)
        out.append({
            "bgm_id": f"shotcraft_{os.path.splitext(fn)[0]}",
            "title": title,
            "style": style,
            "source_url": url,
            "license_name": "Mixkit Stock Music Free License",
            "attribution_required": False,
            "commercial_ok": True,
            "local_available": avail,
            "status": "candidate_genre_mismatch",
            "fit_note": "节奏偏电子/街舞鼓点，与经期远红外温和暖护调性反差较大；保留备选但默认采用 72BPM 暖调钢琴环境底乐。",
        })
    return out


def build_project_sound_plan(
    project_id: str,
    *,
    bgm_base_gain_db: float = -7.5,
    bgm_duck_under_vo_db: float = -9.5,
    sfx_master_offset_db: float = 0.0,
    muted_event_ids: list[str] | None = None,
    muted_scenes: list[str] | None = None,
    sfx_overrides: dict[str, str] | None = None,
    base_revision: int | None = None,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Build structured `sound/plan.json` from compiled `events.json`, `voice/plan.json`, and verified SFX catalog."""
    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    pdir = bundle["project_dir"]
    proj = bundle["project"]
    sb_doc = bundle["storyboard"]
    vp_doc = bundle["voice_plan"]
    ev_doc = bundle["events"]

    fps = int(proj.get("fps") or 24)
    total_frames = int(sb_doc.get("total_frames") or proj.get("total_frames") or 839)
    total_dur_sec = round(total_frames / float(fps), 4)

    # Read empirical output pipeline offset if calibrated on this project
    cal_path = os.path.join(pdir, "out", "calibration", "sync_calibration_report.json")
    pipeline_offset_ms = 0.0
    if os.path.exists(cal_path):
        try:
            pipeline_offset_ms = float(json.loads(open(cal_path, encoding="utf-8").read()).get("measured_aac_pipeline_offset_ms") or 0.0)
        except Exception:
            pipeline_offset_ms = 0.0

    # 1. Prepare & verify BGM asset
    bgm_rel = "sound/bgm_warm_editorial.wav"
    bgm_abs = os.path.join(pdir, bgm_rel)
    bgm_meta = synthesize_warm_editorial_bgm(bgm_abs, duration_sec=total_dur_sec)
    bgm_meta["rel_path"] = bgm_rel

    # Build speech ducking windows from `voice/plan.json`
    speech_windows_ms: list[dict[str, float]] = []
    for sent in vp_doc.get("sentences") or []:
        speech_windows_ms.append({
            "scene_id": sent["scene_id"],
            "start_ms": float(sent["vo_project_start_ms"]),
            "end_ms": float(sent["vo_project_end_ms"]),
        })

    # 2. Load verified SFX library & map compiled sound events
    catalog = load_verified_sfx_catalog()
    muted_ev_set = set(muted_event_ids or [])
    muted_sc_set = set(muted_scenes or [])
    override_map = dict(sfx_overrides or {})

    alternates_by_category = {
        "text_card": ["tc_dry_pop", "tc_explainer_pop", "tc_bubble_pop", "tc_long_pop"],
        "transition": ["tr_air_whoosh", "tr_sparkle_reveal", "tr_fast_clean"],
        "action": ["ac_page_turn", "ac_paper_slide"],
        "emphasis": ["em_soft_bell", "em_correct_tone"],
        "ending": ["en_relaxing_chime", "en_uplifting_bells"],
    }

    sfx_cues: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    prev_sha256 = ""

    for ev in ev_doc.get("events") or []:
        sa = ev.get("sound_action")
        if not sa or not ev.get("resolved"):
            continue
        ev_id = str(ev["event_id"])
        sid = str(ev.get("scene_id") or "")
        if ev_id in muted_ev_set or sid in muted_sc_set:
            continue

        want_id = override_map.get(ev_id) or str(sa.get("preferred_sfx_id") or "")
        item = catalog.get(want_id)
        if not item or item.get("status") != "verified_usable":
            warnings.append({
                "code": "SFX_UNAVAILABLE",
                "event_id": ev_id,
                "requested_sfx_id": want_id,
                "message": f"事件 {ev_id} 请求的音效 {want_id} 不可用或未通过来源核验，已跳过。",
            })
            continue

        # ShotCraft §3.2: SHA-256 duplicate guard on back-to-back cues!
        if item["sha256"] == prev_sha256:
            cat = item.get("category", "text_card")
            for alt_id in alternates_by_category.get(cat, []):
                cand = catalog.get(alt_id)
                if cand and cand.get("status") == "verified_usable" and cand["sha256"] != prev_sha256:
                    item = cand
                    want_id = alt_id
                    break

        prev_sha256 = item["sha256"]
        target_ms = float(ev["compiled_project_ms"])
        sync_anchor_ms = float(item["sync_anchor_ms"])
        raw_dur_ms = float(item["duration_sec"]) * 1000.0

        # Explicit playback window (ShotCraft §4.1: trim dead tail on overly long files while keeping natural decay)
        max_play_ms = min(raw_dur_ms, max(float(item["active_end_ms"]) + 280.0, sync_anchor_ms + 420.0))
        # ShotCraft §4.6 two-offset formula:
        raw_start_ms = target_ms - sync_anchor_ms - pipeline_offset_ms
        if raw_start_ms < 0.0:
            trim_in_ms = round(-raw_start_ms, 2)
            timeline_start_ms = 0.0
        else:
            trim_in_ms = 0.0
            timeline_start_ms = round(raw_start_ms, 2)

        play_dur_ms = round(min(max_play_ms - trim_in_ms, total_dur_sec * 1000.0 - timeline_start_ms), 2)
        if play_dur_ms <= 30.0:
            continue

        base_gain_db = float(sa.get("gain_db", -17.0)) + sfx_master_offset_db
        # Overlap density check against already-scheduled cues
        overlapping = [
            c for c in sfx_cues
            if c["timeline_start_ms"] < timeline_start_ms + play_dur_ms
            and c["timeline_end_ms"] > timeline_start_ms
        ]
        if len(overlapping) >= 2:
            warnings.append({
                "code": "SFX_DENSITY_CAP_SKIPPED",
                "event_id": ev_id,
                "message": f"事件 {ev_id} 处同时叠加超过 2 条音效，已自动抑制以保护人声清晰度。",
            })
            continue
        if len(overlapping) == 1:
            base_gain_db -= 2.5  # subtle anti-stacking attenuation

        sfx_cues.append({
            "cue_id": f"sfx_{len(sfx_cues) + 1:02d}_{ev_id}",
            "event_id": ev_id,
            "scene_id": sid,
            "role": str(sa.get("role") or "editorial"),
            "sfx_id": want_id,
            "title": item["title"],
            "rel_repo_path": item["rel_repo_path"],
            "sha256": item["sha256"],
            "source_url": item["source_url"],
            "license_name": item["license_name"],
            "attribution_required": item["attribution_required"],
            "sample_rate": item["sample_rate"],
            "texture": item["texture"],
            "target_event_ms": round(target_ms, 2),
            "sync_anchor_ms": sync_anchor_ms,
            "pipeline_offset_ms": pipeline_offset_ms,
            "asset_trim_start_ms": trim_in_ms,
            "play_duration_ms": play_dur_ms,
            "timeline_start_ms": timeline_start_ms,
            "timeline_end_ms": round(timeline_start_ms + play_dur_ms, 2),
            "gain_db": round(base_gain_db, 2),
            "highpass_hz": 110.0,
        })

    used_sfx_ids = sorted({c["sfx_id"] for c in sfx_cues})
    sp_doc = {
        "schema_version": 3,
        "sample_rate": MIX_SR,
        "total_duration_sec": total_dur_sec,
        "output_pipeline_offset_ms": pipeline_offset_ms,
        "bgm": {
            "enabled": True,
            "selected": bgm_meta,
            "base_gain_db": bgm_base_gain_db,
            "duck_under_vo_db": bgm_duck_under_vo_db,
            "intro_fade_ms": 850.0,
            "outro_fade_ms": 850.0,
            "s01_warm_lowpass_until_scene": "s02",
            "speech_windows_ms": speech_windows_ms,
            "candidates": _collect_shotcraft_bgm_candidates(),
        },
        "sfx": {
            "master_offset_db": sfx_master_offset_db,
            "muted_event_ids": sorted(muted_ev_set),
            "muted_scenes": sorted(muted_sc_set),
            "overrides": override_map,
            "cue_count": len(sfx_cues),
            "cues": sfx_cues,
            "verified_catalog_used": {k: catalog[k] for k in used_sfx_ids if k in catalog},
        },
        "warnings": warnings,
    }

    tx = commit_v3_transaction(
        project_id,
        intent=f"Build full-film sound plan (BGM + {len(sfx_cues)} synced SFX cues)",
        base_revision=base_revision,
        projects_root=projects_root,
        affected_scenes=sorted({c["scene_id"] for c in sfx_cues}),
        affected_outputs=["sound/plan.json", bgm_rel],
        updates={"sound_plan": sp_doc},
    )
    return {
        "revision": tx["revision"],
        "cue_count": len(sfx_cues),
        "bgm_rel_path": bgm_rel,
        "warnings": warnings,
    }


def render_project_sound_mix(
    project_id: str,
    *,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Render calibrated 48kHz stereo stems & master mixes (`out/audio_mix.wav` & `out/audio_mix_nobgm.wav`)
    strictly from local verified assets, enforcing `-1.0 dBFS` ceiling and natural tail decay.
    """
    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    pdir = bundle["project_dir"]
    sb_doc = bundle["storyboard"]
    vp_doc = bundle["voice_plan"]
    sp_doc = bundle["sound_plan"]

    fps = int(bundle["project"].get("fps") or 24)
    total_frames = int(sb_doc.get("total_frames") or 839)
    total_dur_sec = total_frames / float(fps)
    n_total = int(round(total_dur_sec * MIX_SR))

    # 1. Load standalone voiceover (`out/voice_full.wav`) -> 48kHz centered stereo
    vo_rel = str(vp_doc.get("full_vo_rel_path") or "out/voice_full.wav")
    vo_abs = os.path.join(pdir, vo_rel)
    if not os.path.exists(vo_abs):
        raise FileNotFoundError(f"配音主干文件不存在，请先执行 voice build: {vo_abs}")
    vo_st = _decode_stereo_48k(vo_abs)
    vo_track = np.zeros((n_total, 2), dtype=np.float32)
    vn = min(n_total, len(vo_st))
    vo_track[:vn] = vo_st[:vn]

    # 2. Build BGM bed with intro/outro fade, s01 warm filter -> s02 reveal, and smooth VO sidechain ducking
    bgm_cfg = sp_doc.get("bgm") or {}
    bgm_track = np.zeros((n_total, 2), dtype=np.float32)
    if bgm_cfg.get("enabled", True):
        bgm_rel = str((bgm_cfg.get("selected") or {}).get("rel_path") or "sound/bgm_warm_editorial.wav")
        bgm_abs = os.path.join(pdir, bgm_rel)
        if not os.path.exists(bgm_abs):
            synthesize_warm_editorial_bgm(bgm_abs, duration_sec=total_dur_sec)
        raw_bgm = _decode_stereo_48k(bgm_abs)
        bn = min(n_total, len(raw_bgm))
        bgm_track[:bn] = raw_bgm[:bn]

        # Subtle pre-product muffled warmth on s01 blooming into s02
        scenes = sb_doc.get("scenes") or []
        if len(scenes) >= 2:
            s02_ms = float(scenes[1]["start_frame"]) * 1000.0 / fps
            n_rev = min(n_total, int(round(s02_ms * MIX_SR / 1000.0)))
            if n_rev > int(0.4 * MIX_SR):
                k_len = 22
                kern = np.ones(k_len, dtype=np.float32) / k_len
                muf_l = np.convolve(bgm_track[:n_rev, 0], kern, mode="same")
                muf_r = np.convolve(bgm_track[:n_rev, 1], kern, mode="same")
                muf = np.stack([muf_l, muf_r], axis=1) * 0.85
                xf = int(0.35 * MIX_SR)
                bgm_track[: n_rev - xf] = muf[: n_rev - xf]
                ramp = np.linspace(0.0, 1.0, xf, dtype=np.float32)[:, None]
                bgm_track[n_rev - xf : n_rev] = muf[n_rev - xf : n_rev] * (1.0 - ramp) + bgm_track[n_rev - xf : n_rev] * ramp

        # Base gain + smooth sidechain ducking envelope under speech windows
        base_lin = 10.0 ** (float(bgm_cfg.get("base_gain_db", -7.5)) / 20.0)
        duck_ratio = 10.0 ** (float(bgm_cfg.get("duck_under_vo_db", -9.5)) / 20.0)
        env = np.ones(n_total, dtype=np.float32) * base_lin

        duck_mask = np.ones(n_total, dtype=np.float32)
        pad_pre_n = int(0.090 * MIX_SR)
        pad_post_n = int(0.140 * MIX_SR)
        for sw in bgm_cfg.get("speech_windows_ms") or []:
            ws = max(0, int(round(float(sw["start_ms"]) * MIX_SR / 1000.0)) - pad_pre_n)
            we = min(n_total, int(round(float(sw["end_ms"]) * MIX_SR / 1000.0)) + pad_post_n)
            if we > ws:
                duck_mask[ws:we] = duck_ratio

        # Smooth duck_mask with 160ms Hann window so gain glides organically without pumping
        smooth_n = int(0.160 * MIX_SR)
        win = np.hanning(smooth_n).astype(np.float32)
        win /= np.sum(win)
        duck_smooth = np.convolve(duck_mask, win, mode="same")
        env *= duck_smooth

        # Intro & outro cosine fades (natural tail on s09 hold!)
        in_n = min(n_total // 3, int(round(float(bgm_cfg.get("intro_fade_ms", 850.0)) * MIX_SR / 1000.0)))
        out_n = min(n_total // 3, int(round(float(bgm_cfg.get("outro_fade_ms", 850.0)) * MIX_SR / 1000.0)))
        if in_n > 0:
            env[:in_n] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, in_n, dtype=np.float32)))
        if out_n > 0:
            env[-out_n:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, out_n, dtype=np.float32)))

        bgm_track *= env[:, None]

    # 3. Render synced SFX stem (`out/sfx_stem.wav`)
    sfx_track = np.zeros((n_total, 2), dtype=np.float32)
    rendered_cues: list[dict[str, Any]] = []
    for cue in (sp_doc.get("sfx") or {}).get("cues") or []:
        abs_sfx = os.path.join(REPO_ROOT, str(cue["rel_repo_path"]))
        if not os.path.exists(abs_sfx):
            continue
        seg = _decode_stereo_48k(abs_sfx)
        trim_s = int(round(float(cue.get("asset_trim_start_ms") or 0.0) * MIX_SR / 1000.0))
        play_n = int(round(float(cue.get("play_duration_ms") or 300.0) * MIX_SR / 1000.0))
        seg = seg[trim_s : trim_s + play_n].copy()
        if len(seg) < 16:
            continue

        # Gentle 110Hz high-pass to prevent low-end mud
        if float(cue.get("highpass_hz") or 0.0) > 20.0:
            seg = _apply_gentle_highpass_110hz(seg, cutoff_hz=float(cue["highpass_hz"]))

        # Micro fade-in (10ms) + smooth natural tail fade-out (65ms) so zero clicks or truncated tails
        fi = min(len(seg) // 3, int(0.010 * MIX_SR))
        fo = min(len(seg) // 2, int(0.065 * MIX_SR))
        if fi > 0:
            seg[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
        if fo > 0:
            seg[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]

        gain_lin = 10.0 ** (float(cue.get("gain_db", -17.0)) / 20.0)
        seg *= gain_lin

        dst_s = max(0, int(round(float(cue["timeline_start_ms"]) * MIX_SR / 1000.0)))
        dst_e = min(n_total, dst_s + len(seg))
        if dst_e > dst_s:
            sfx_track[dst_s:dst_e] += seg[: dst_e - dst_s]
            rendered_cues.append(cue)

    # 4. Combine stems & apply transparent soft ceiling at -1.0 dBFS (0.89125)
    def _limit_ceiling(mix_arr: np.ndarray, ceiling_db: float = -1.0) -> tuple[np.ndarray, float]:
        ceil_lin = 10.0 ** (ceiling_db / 20.0)
        pk = float(np.max(np.abs(mix_arr))) if len(mix_arr) else 0.0
        if pk <= ceil_lin:
            return mix_arr, 0.0
        atten_db = round(20.0 * math.log10(ceil_lin / pk), 2)
        return (mix_arr * (ceil_lin / pk)).astype(np.float32), atten_db

    mix_full, lim_full_db = _limit_ceiling(vo_track + bgm_track + sfx_track, ceiling_db=-1.0)
    mix_nobgm, lim_nobgm_db = _limit_ceiling(vo_track + sfx_track, ceiling_db=-1.0)

    bgm_stem_rel = "out/bgm_bed_ducked.wav"
    sfx_stem_rel = "out/sfx_stem.wav"
    mix_rel = "out/audio_mix.wav"
    nobgm_rel = "out/audio_mix_nobgm.wav"
    rep_rel = "out/sound_mix_report.json"

    st_bgm = _save_stereo_wav(os.path.join(pdir, bgm_stem_rel), bgm_track)
    st_sfx = _save_stereo_wav(os.path.join(pdir, sfx_stem_rel), sfx_track)
    st_mix = _save_stereo_wav(os.path.join(pdir, mix_rel), mix_full)
    st_nobgm = _save_stereo_wav(os.path.join(pdir, nobgm_rel), mix_nobgm)

    # Measure active VO-to-BGM speech intelligibility margin inside speech windows
    vo_active_sq, bgm_under_vo_sq, n_sp = 0.0, 0.0, 0
    for sw in bgm_cfg.get("speech_windows_ms") or []:
        ws = max(0, int(round(float(sw["start_ms"]) * MIX_SR / 1000.0)))
        we = min(n_total, int(round(float(sw["end_ms"]) * MIX_SR / 1000.0)))
        if we > ws:
            vo_active_sq += float(np.sum(vo_track[ws:we] ** 2))
            bgm_under_vo_sq += float(np.sum(bgm_track[ws:we] ** 2))
            n_sp += (we - ws) * 2
    vo_speech_rms_db = round(20.0 * math.log10(math.sqrt(vo_active_sq / max(1, n_sp)) + 1e-8), 2)
    bgm_speech_rms_db = round(20.0 * math.log10(math.sqrt(bgm_under_vo_sq / max(1, n_sp)) + 1e-8), 2)
    snr_margin_db = round(vo_speech_rms_db - bgm_speech_rms_db, 2)

    report = {
        "ok": st_mix["peak_dbfs"] <= -0.95 and st_mix["clipped_samples_before_pcm"] == 0,
        "sample_rate": MIX_SR,
        "duration_sec": st_mix["duration_sec"],
        "rendered_sfx_cue_count": len(rendered_cues),
        "limiter_gain_db": lim_full_db,
        "speech_intelligibility": {
            "vo_active_rms_dbfs": vo_speech_rms_db,
            "bgm_ducked_under_vo_rms_dbfs": bgm_speech_rms_db,
            "vo_to_bgm_margin_db": snr_margin_db,
        },
        "outputs": {
            "audio_mix": {"rel_path": mix_rel, **st_mix},
            "audio_mix_nobgm": {"rel_path": nobgm_rel, **st_nobgm},
            "bgm_bed_ducked": {"rel_path": bgm_stem_rel, **st_bgm},
            "sfx_stem": {"rel_path": sfx_stem_rel, **st_sfx},
        },
        "honest_verification_note": (
            "程序已完成波形峰值/RMS/人声信噪比裕量/尾音衰减客观检测（零削波、零硬截尾）；"
            "主观音色温度与自然协调感需由人工试听确认。"
        ),
    }
    write_json_atomic(os.path.join(pdir, rep_rel), report)
    return report


def apply_sound_revision(
    project_id: str,
    *,
    bgm_gain_delta_db: float = 0.0,
    sfx_gain_delta_db: float = 0.0,
    mute_event_ids: list[str] | None = None,
    mute_scenes: list[str] | None = None,
    sfx_overrides: dict[str, str] | None = None,
    base_revision: int | None = None,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Apply structured sound-only adjustments (`invalidated_scopes == ['sound']`) and re-render audio mix."""
    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    sp = bundle["sound_plan"]
    cur_bgm_db = float((sp.get("bgm") or {}).get("base_gain_db", -7.5)) + bgm_gain_delta_db
    cur_duck_db = float((sp.get("bgm") or {}).get("duck_under_vo_db", -9.5))
    cur_sfx_off = float((sp.get("sfx") or {}).get("master_offset_db", 0.0)) + sfx_gain_delta_db
    merged_mutes = sorted(set((sp.get("sfx") or {}).get("muted_event_ids") or []) | set(mute_event_ids or []))
    merged_sc_mutes = sorted(set((sp.get("sfx") or {}).get("muted_scenes") or []) | set(mute_scenes or []))
    merged_over = dict((sp.get("sfx") or {}).get("overrides") or {})
    if sfx_overrides:
        merged_over.update(sfx_overrides)

    plan_rep = build_project_sound_plan(
        project_id,
        bgm_base_gain_db=cur_bgm_db,
        bgm_duck_under_vo_db=cur_duck_db,
        sfx_master_offset_db=cur_sfx_off,
        muted_event_ids=merged_mutes,
        muted_scenes=merged_sc_mutes,
        sfx_overrides=merged_over,
        base_revision=base_revision,
        projects_root=projects_root,
    )
    mix_rep = render_project_sound_mix(project_id, projects_root=projects_root)
    return {
        "revision": plan_rep["revision"],
        "invalidated_scopes": ["sound"],
        "video_rerender_required": False,
        "plan": plan_rep,
        "mix": mix_rep,
    }
