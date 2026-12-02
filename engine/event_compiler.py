"""Unified Event Compiler & Controlled Audio-Visual Sync Calibration (T05 & Section 6.3).

Guarantees:
  - Single event table (`events.json`) drives subtitle emphasis, visual recipe motions, and SFX cues.
  - Preserves millisecond audio precision (`lead_trim_ms`, `trimmed_offset_ms`, `vo_project_start_ms`),
    converting to integer frames ONLY at the final compilation boundary (`round(ms * fps / 1000)`).
  - Supports repeated keywords (`occurrence` 1..N), cross-token multi-word spans, `word_span` IDs,
    `char_range`, scene-relative frame anchors, and `manual_override_ms` / `manual_override_frame`.
  - Never silently drops unmatched anchors onto frame 0: emits `UNMATCHED_EVENT_ANCHOR` with `resolved=False`.
  - Reports `LOW_CONFIDENCE_ALIGNMENT` when alignment comes from a proportional fallback adapter.
  - Implements ShotCraft §4.6 two-offset audio-visual calibration probe (`sync_anchor_ms` + `output_pipeline_offset_ms`),
    proving `< 1 frame` AV sync error on real encoded H.264 + AAC `.mp4` output.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import wave
from typing import Any

import numpy as np

from engine.project_store import commit_v3_transaction, load_v3_bundle, write_json_atomic

CALIB_SR = 48000


def _find_nth_substring(haystack: str, needle: str, occurrence: int = 1) -> tuple[int, int] | None:
    if not needle or occurrence < 1:
        return None
    start = 0
    for idx in range(1, occurrence + 1):
        pos = haystack.find(needle, start)
        if pos < 0:
            return None
        if idx == occurrence:
            return pos, pos + len(needle)
        start = pos + 1
    return None


def _resolve_char_span_ms(
    char_start: int,
    char_end: int,
    align_entry: dict[str, Any],
) -> tuple[float, float] | None:
    """Resolve `[char_start, char_end)` across 1 or multiple WordBoundary/char tokens in millisecond space."""
    tokens = align_entry.get("tokens") or []
    overlapping = [
        tk for tk in tokens
        if isinstance(tk.get("char_range"), list)
        and len(tk["char_range"]) == 2
        and tk["char_range"][0] >= 0
        and tk["char_range"][0] < char_end
        and tk["char_range"][1] > char_start
    ]
    if not overlapping:
        return None
    first = overlapping[0]
    last = overlapping[-1]
    t0 = float(first["project_offset_ms"])
    # Interpolate inside first token if keyword starts mid-token
    f_cs, f_ce = first["char_range"]
    if f_ce > f_cs and char_start > f_cs:
        frac = (char_start - f_cs) / float(f_ce - f_cs)
        t0 += frac * float(first.get("duration_ms", 0.0))
    t1 = float(last["project_offset_ms"]) + float(last.get("duration_ms", 120.0))
    return round(t0, 2), round(t1, 2)


def _resolve_word_span_ms(span_spec: str, align_entry: dict[str, Any]) -> tuple[float, float] | None:
    tokens = align_entry.get("tokens") or []
    by_id = {str(t.get("span_id")): (idx, t) for idx, t in enumerate(tokens)}
    parts = [p.strip() for p in span_spec.split("-") if p.strip()]
    if len(parts) == 1 and parts[0] in by_id:
        _, tk = by_id[parts[0]]
        t0 = float(tk["project_offset_ms"])
        return round(t0, 2), round(t0 + float(tk.get("duration_ms", 120.0)), 2)
    if len(parts) == 2 and parts[0] in by_id and parts[1] in by_id:
        i0, _ = by_id[parts[0]]
        i1, _ = by_id[parts[1]]
        if i0 > i1:
            i0, i1 = i1, i0
        sub = tokens[i0 : i1 + 1]
        t0 = float(sub[0]["project_offset_ms"])
        t1 = float(sub[-1]["project_offset_ms"]) + float(sub[-1].get("duration_ms", 120.0))
        return round(t0, 2), round(t1, 2)
    return None


def resolve_single_event(
    ev: dict[str, Any],
    *,
    scenes_by_id: dict[str, dict[str, Any]],
    alignments_by_scene: dict[str, dict[str, Any]],
    alignments_by_id: dict[str, dict[str, Any]],
    fps: int,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Resolve one event specification to exact project milliseconds & frame without silent fallback to 0."""
    out = dict(ev)
    warns: list[dict[str, Any]] = []
    ev_id = str(ev.get("event_id") or "unnamed_event")
    sid = str(ev.get("scene_id") or "")
    sc = scenes_by_id.get(sid)
    frame_ms = 1000.0 / fps

    if not sc:
        out.update({"resolved": False, "compiled_project_ms": None, "compiled_frame": None, "compiled_local_frame": None})
        warns.append({
            "code": "UNMATCHED_EVENT_SCENE",
            "event_id": ev_id,
            "scene_id": sid,
            "message": f"事件 {ev_id} 指向不存在的镜头 {sid}",
        })
        return out, warns

    sf = int(sc["start_frame"])
    ef = int(sc["end_frame"])
    scene_start_ms = sf * frame_ms
    offset_ms = float(ev.get("offset_ms") or 0.0)

    # Check explicit manual override first (preserving audit record)
    if ev.get("manual_override_ms") is not None:
        comp_ms = round(float(ev["manual_override_ms"]), 2)
        comp_frame = max(0, int(round(comp_ms / frame_ms)))
        out.update({
            "resolved": True,
            "override_applied": True,
            "compiled_project_ms": comp_ms,
            "compiled_end_ms": round(comp_ms + float(ev.get("duration_ms") or 240.0), 2),
            "compiled_frame": comp_frame,
            "compiled_local_frame": comp_frame - sf,
        })
        return out, warns

    if ev.get("manual_override_frame") is not None:
        comp_frame = max(0, int(ev["manual_override_frame"]))
        comp_ms = round(comp_frame * frame_ms, 2)
        out.update({
            "resolved": True,
            "override_applied": True,
            "compiled_project_ms": comp_ms,
            "compiled_end_ms": round(comp_ms + float(ev.get("duration_ms") or 240.0), 2),
            "compiled_frame": comp_frame,
            "compiled_local_frame": comp_frame - sf,
        })
        return out, warns

    anchor = ev.get("anchor") or {}
    kind = str(anchor.get("kind") or "scene_frame")
    align = alignments_by_id.get(str(anchor.get("alignment_id") or "")) or alignments_by_scene.get(sid)

    span_ms: tuple[float, float] | None = None
    if kind == "scene_frame":
        rel_f = float(anchor.get("offset_frames") or 0.0)
        t0 = scene_start_ms + rel_f * frame_ms
        dur = float(anchor.get("duration_frames") or 12.0) * frame_ms
        span_ms = (round(t0, 2), round(t0 + dur, 2))
    elif kind == "scene_end":
        back_f = float(anchor.get("before_end_frames") or 0.0)
        t0 = ef * frame_ms - back_f * frame_ms
        span_ms = (round(t0, 2), round(ef * frame_ms, 2))
    elif kind in ("keyword", "char_range", "word_span"):
        if not align:
            warns.append({
                "code": "MISSING_SCENE_ALIGNMENT",
                "event_id": ev_id,
                "scene_id": sid,
                "message": f"事件 {ev_id} 需要语音对齐数据，但镜头 {sid} 尚未生成 voice/alignment.json",
            })
        else:
            conf = float(align.get("confidence", 1.0))
            if conf < 0.85:
                warns.append({
                    "code": "LOW_CONFIDENCE_ALIGNMENT",
                    "event_id": ev_id,
                    "scene_id": sid,
                    "confidence": conf,
                    "source": align.get("source"),
                    "message": f"事件 {ev_id} 所在镜头 {sid} 使用近似字符对齐 (confidence={conf:.2f})，建议审片复核或人工微调。",
                })
            vo_txt = str(align.get("vo_text") or sc.get("vo_text") or "")
            if kind == "keyword":
                kw = str(anchor.get("keyword") or "")
                occ = int(anchor.get("occurrence") or 1)
                found = _find_nth_substring(vo_txt, kw, occurrence=occ)
                if found is not None:
                    out["resolved_char_range"] = [found[0], found[1]]
                    span_ms = _resolve_char_span_ms(found[0], found[1], align)
            elif kind == "char_range":
                cr = anchor.get("char_range") or [-1, -1]
                if len(cr) == 2 and int(cr[1]) > int(cr[0]) >= 0:
                    span_ms = _resolve_char_span_ms(int(cr[0]), int(cr[1]), align)
            elif kind == "word_span":
                span_ms = _resolve_word_span_ms(str(anchor.get("span_id") or ""), align)

    if span_ms is None:
        # Hard contract: DO NOT silently fall back to sentence/scene start!
        out.update({
            "resolved": False,
            "override_applied": False,
            "compiled_project_ms": None,
            "compiled_end_ms": None,
            "compiled_frame": None,
            "compiled_local_frame": None,
        })
        warns.append({
            "code": "UNMATCHED_EVENT_ANCHOR",
            "event_id": ev_id,
            "scene_id": sid,
            "anchor": anchor,
            "message": f"事件 {ev_id} 的锚点 {anchor} 未能匹配，已显式标记为未解析（拒绝静默回退到句首）。",
        })
        return out, warns

    comp_ms = round(max(0.0, span_ms[0] + offset_ms), 2)
    comp_end_ms = round(max(comp_ms + 40.0, span_ms[1] + offset_ms), 2)
    comp_frame = max(0, int(round(comp_ms / frame_ms)))
    out.update({
        "resolved": True,
        "override_applied": False,
        "alignment_confidence": float(align.get("confidence", 1.0)) if align else 1.0,
        "compiled_project_ms": comp_ms,
        "compiled_end_ms": comp_end_ms,
        "compiled_frame": comp_frame,
        "compiled_local_frame": comp_frame - sf,
    })
    return out, warns


def generate_default_events_for_storyboard(
    storyboard: dict[str, Any],
    voice_alignment: dict[str, Any],
) -> list[dict[str, Any]]:
    """Generate a restrained, unified semantic event table linking subtitle keywords, visual recipe beats, and SFX."""
    scenes = storyboard.get("scenes") or []
    events: list[dict[str, Any]] = []

    for idx, sc in enumerate(scenes):
        sid = str(sc.get("scene_id") or f"s{idx + 1:02d}")
        vo_txt = str(sc.get("vo_text") or "")
        recipe_id = str(sc.get("recipe_id") or "sc_live_clip_stage")
        trans_in = str(sc.get("transition_in") or "none")

        # 1. Restrained transition events (only on warm_leak or key chapter turns, never every cut)
        if idx > 0 and trans_in == "warm_leak":
            events.append({
                "event_id": f"{sid}_warm_transition",
                "scene_id": sid,
                "anchor": {"kind": "scene_frame", "offset_frames": 0, "duration_frames": 16},
                "offset_ms": 0.0,
                "visual_action": {"type": "transition_warm_leak", "target": sid},
                "sound_action": {
                    "role": "transition_soft",
                    "preferred_sfx_id": "tr_sparkle_reveal" if idx == 1 else "tr_air_whoosh",
                    "gain_db": -16.5 if idx == 1 else -18.5,
                },
            })

        # 2. Recipe-specific visual + sound choreography
        if recipe_id == "sc_blur_slide_title":
            events.append({
                "event_id": f"{sid}_hero_title_reveal",
                "scene_id": sid,
                "anchor": {"kind": "scene_frame", "offset_frames": 4, "duration_frames": 14},
                "offset_ms": 0.0,
                "visual_action": {"type": "blur_slide_title", "target": "hero_title"},
                "sound_action": {"role": "card_reveal", "preferred_sfx_id": "ac_paper_slide", "gain_db": -18.0},
            })

        if sc.get("top_scrim_card") and sid == "s03":
            # Gentle paper/patch foley when peeling pure white patch
            events.append({
                "event_id": f"{sid}_patch_peel_foley",
                "scene_id": sid,
                "anchor": {"kind": "keyword", "keyword": "纯白贴片", "occurrence": 1},
                "offset_ms": -60.0,
                "visual_action": {"type": "emphasize_badge", "target": "top_scrim_card"},
                "sound_action": {"role": "foley_patch", "preferred_sfx_id": "ac_page_turn", "gain_db": -17.5},
            })

        if recipe_id == "sc_hero_park_pill_deal" and sc.get("pills"):
            # ShotCraft S2 anti-machine-gun rule: alternating samples + descending gain ladder!
            alt_samples = ["tc_dry_pop", "tc_explainer_pop", "tc_bubble_pop"]
            gain_ladder = [-16.5, -18.5, -20.5]
            stagger_frames = [8, 17, 25]  # shrinking intervals (9f -> 8f) per Emil choreograph rule 3
            for p_i, pill in enumerate((sc.get("pills") or [])[:3]):
                events.append({
                    "event_id": f"{sid}_pill_deal_{p_i + 1:02d}",
                    "scene_id": sid,
                    "anchor": {"kind": "scene_frame", "offset_frames": stagger_frames[p_i], "duration_frames": 15},
                    "offset_ms": 0.0,
                    "visual_action": {"type": "pill_deal", "target": f"pill_{pill.get('code', p_i + 1)}"},
                    "sound_action": {
                        "role": "pill_deal",
                        "preferred_sfx_id": alt_samples[p_i % len(alt_samples)],
                        "gain_db": gain_ladder[p_i],
                    },
                })

        if recipe_id == "sc_reg_magnifier_focus":
            events.append({
                "event_id": f"{sid}_reg_callout_lock",
                "scene_id": sid,
                "anchor": {"kind": "keyword", "keyword": "二类医疗器械", "occurrence": 1},
                "offset_ms": 0.0,
                "visual_action": {"type": "reg_loupe_lock", "target": "approval_callout"},
                "sound_action": {"role": "trust_bell", "preferred_sfx_id": "em_soft_bell", "gain_db": -17.5},
            })

        if recipe_id == "sc_family_lockup_outro":
            events.append({
                "event_id": f"{sid}_outro_settle_chime",
                "scene_id": sid,
                "anchor": {"kind": "keyword", "keyword": "温暖守护", "occurrence": 1},
                "offset_ms": 0.0,
                "visual_action": {"type": "outro_lockup", "target": "family_packshot"},
                "sound_action": {"role": "outro_chime", "preferred_sfx_id": "en_relaxing_chime", "gain_db": -16.5},
            })

        # 3. Keyword emphasis events (tracking explicit occurrence for repeated substrings)
        seen_kw_counts: dict[str, int] = {}
        all_kws = [(k, "accent") for k in (sc.get("subtitle_keywords") or [])] + [
            (w, "warn") for w in (sc.get("subtitle_warn_keywords") or [])
        ]
        for kw_idx, (kw, style_kind) in enumerate(all_kws, start=1):
            seen_kw_counts[kw] = seen_kw_counts.get(kw, 0) + 1
            occ = seen_kw_counts[kw]
            if _find_nth_substring(vo_txt, kw, occurrence=occ) is not None:
                events.append({
                    "event_id": f"{sid}_kw_{kw_idx:02d}",
                    "scene_id": sid,
                    "anchor": {"kind": "keyword", "keyword": kw, "occurrence": occ},
                    "offset_ms": 0.0,
                    "visual_action": {"type": "subtitle_keyword", "keyword": kw, "style": style_kind},
                    "sound_action": None,
                })

    return events


def compile_project_events(
    project_id: str,
    *,
    custom_events: list[dict[str, Any]] | None = None,
    regenerate_defaults: bool = False,
    base_revision: int | None = None,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Compile `events.json` and propagate compiled emphasis & cue keyword highlights onto `storyboard.json`."""
    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    proj = bundle["project"]
    sb_doc = dict(bundle["storyboard"])
    va_doc = bundle["voice_alignment"]
    ev_prev = bundle["events"]

    fps = int(proj.get("fps") or 24)
    scenes = [dict(s) for s in (sb_doc.get("scenes") or [])]
    scenes_by_id = {str(s["scene_id"]): s for s in scenes if s.get("scene_id")}
    aligns = va_doc.get("alignments") or []
    aligns_by_scene = {str(a["scene_id"]): a for a in aligns if a.get("scene_id")}
    aligns_by_id = {str(a["alignment_id"]): a for a in aligns if a.get("alignment_id")}

    if custom_events is not None:
        raw_events = custom_events
    elif regenerate_defaults or not (ev_prev.get("events")):
        raw_events = generate_default_events_for_storyboard(sb_doc, va_doc)
    else:
        raw_events = ev_prev.get("events") or []

    compiled_events: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    for raw_ev in raw_events:
        comp_ev, ev_warns = resolve_single_event(
            raw_ev,
            scenes_by_id=scenes_by_id,
            alignments_by_scene=aligns_by_scene,
            alignments_by_id=aligns_by_id,
            fps=fps,
        )
        compiled_events.append(comp_ev)
        warnings.extend(ev_warns)

    # Propagate compiled keyword highlights & visual beat frames into storyboard scene cues
    for sc in scenes:
        sid = str(sc["scene_id"])
        sc_events = [e for e in compiled_events if e.get("scene_id") == sid and e.get("resolved")]
        emph_frames: list[int] = []
        pill_frames: list[int] = []
        reg_frame: int | None = None

        kw_accents: list[str] = []
        kw_warns: list[str] = []
        for e in sc_events:
            va = e.get("visual_action") or {}
            vtype = va.get("type")
            lf = int(e.get("compiled_local_frame") or 0)
            if vtype == "subtitle_keyword":
                emph_frames.append(lf)
                if va.get("style") == "warn":
                    kw_warns.append(str(va.get("keyword") or ""))
                else:
                    kw_accents.append(str(va.get("keyword") or ""))
            elif vtype == "pill_deal":
                pill_frames.append(lf)
            elif vtype == "reg_loupe_lock":
                reg_frame = lf

        sc["emphasis_frames"] = sorted(set(emph_frames))
        if pill_frames:
            sc["pill_deal_frames"] = pill_frames
        if reg_frame is not None:
            sc["reg_callout_frame"] = reg_frame

        updated_cues: list[dict[str, Any]] = []
        for cue in sc.get("cues") or []:
            c_copy = dict(cue)
            c_txt = str(c_copy.get("text") or "")
            c_copy["keywords"] = [k for k in kw_accents if k and k in c_txt]
            c_copy["warnKeywords"] = [w for w in kw_warns if w and w in c_txt]
            updated_cues.append(c_copy)
        sc["cues"] = updated_cues

    sb_doc["scenes"] = scenes
    ev_doc = {
        "schema_version": 3,
        "fps": fps,
        "event_count": len(compiled_events),
        "resolved_count": sum(1 for e in compiled_events if e.get("resolved")),
        "unresolved_count": sum(1 for e in compiled_events if not e.get("resolved")),
        "events": compiled_events,
        "warnings": warnings,
    }

    tx = commit_v3_transaction(
        project_id,
        intent=f"Compile unified events ({ev_doc['resolved_count']}/{ev_doc['event_count']} resolved)",
        base_revision=base_revision,
        projects_root=projects_root,
        affected_scenes=list(scenes_by_id.keys()),
        affected_outputs=["events.json", "storyboard.json"],
        updates={"events": ev_doc, "storyboard": sb_doc},
    )
    return {
        "revision": tx["revision"],
        "event_count": ev_doc["event_count"],
        "resolved_count": ev_doc["resolved_count"],
        "unresolved_count": ev_doc["unresolved_count"],
        "warnings": warnings,
        "events": compiled_events,
    }


def _write_impulse_sfx_wav(path: str, *, duration_sec: float = 0.45, sync_anchor_ms: float = 125.0, sr: int = CALIB_SR) -> None:
    """Create a deterministic test SFX WAV whose perceptual/amplitude peak sits at `sync_anchor_ms` (not 0ms)."""
    n = int(round(duration_sec * sr))
    arr = np.zeros(n, dtype=np.float32)
    peak_idx = int(round(sync_anchor_ms * sr / 1000.0))
    # Pre-attack soft ramp (20ms) -> sharp peak=0.92 at `peak_idx` -> 80ms decay
    pre = int(0.015 * sr)
    post = int(0.080 * sr)
    i0 = max(0, peak_idx - pre)
    i1 = min(n, peak_idx + post)
    t_local = np.arange(i1 - i0, dtype=np.float32) / sr
    carrier = np.cos(2.0 * np.pi * 1800.0 * (np.arange(i1 - i0, dtype=np.float32) - (peak_idx - i0)) / sr)
    env = np.ones(i1 - i0, dtype=np.float32)
    if peak_idx > i0:
        env[: peak_idx - i0] = np.linspace(0.0, 1.0, peak_idx - i0, dtype=np.float32) ** 2
    if i1 > peak_idx:
        decay_t = np.arange(i1 - peak_idx, dtype=np.float32) / sr
        env[peak_idx - i0 :] = np.exp(-decay_t * 45.0)
    arr[i0:i1] = 0.92 * env * carrier
    arr[peak_idx] = 0.95  # exact unambiguous global peak at `peak_idx`

    pcm16 = np.clip(arr * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())


def build_and_verify_sync_calibration_clip(
    out_dir: str,
    *,
    fps: int = 24,
    total_frames: int = 48,
    target_flash_frame: int = 24,
    sfx_sync_anchor_ms: float = 125.0,
) -> dict[str, Any]:
    """Render a controlled H.264 + AAC `.mp4` calibration film, measure empirical AAC pipeline offset,
    apply ShotCraft §4.6 two-offset compensation (`target_ms - sync_anchor_ms - pipeline_offset_ms`),
    and decode the final `.mp4` to verify `|audio_peak - visual_flash| <= 1.0 frame`.
    """
    os.makedirs(out_dir, exist_ok=True)
    frame_ms = 1000.0 / fps
    target_ms = target_flash_frame * frame_ms
    total_dur_sec = total_frames / float(fps)

    sfx_wav = os.path.join(out_dir, "calib_impulse_sfx.wav")
    _write_impulse_sfx_wav(sfx_wav, duration_sec=0.45, sync_anchor_ms=sfx_sync_anchor_ms, sr=CALIB_SR)

    # Generate raw grayscale video frames (`360x640`, dark=16, target_flash_frame=250)
    w, h = 360, 640
    raw_vid = os.path.join(out_dir, "_calib_raw.gray")
    dark_frame = np.full((h, w), 16, dtype=np.uint8).tobytes()
    white_frame = np.full((h, w), 250, dtype=np.uint8).tobytes()
    with open(raw_vid, "wb") as fv:
        for f_idx in range(total_frames):
            fv.write(white_frame if f_idx == target_flash_frame else dark_frame)

    def _mux_test_mp4(mp4_path: str, pipeline_comp_ms: float) -> tuple[int, float]:
        # Place SFX using ShotCraft §4.6 formula: start_ms = target_ms - sync_anchor_ms - pipeline_comp_ms
        place_ms = target_ms - sfx_sync_anchor_ms - pipeline_comp_ms
        n_total = int(round(total_dur_sec * CALIB_SR))
        track = np.zeros(n_total, dtype=np.float32)
        with wave.open(sfx_wav, "rb") as wf:
            sfx_pcm = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32767.0
        s_idx = int(round(place_ms * CALIB_SR / 1000.0))
        if s_idx >= 0:
            e_idx = min(n_total, s_idx + len(sfx_pcm))
            track[s_idx:e_idx] = sfx_pcm[: e_idx - s_idx]
        else:
            trim_in = -s_idx
            rem = sfx_pcm[trim_in:]
            e_idx = min(n_total, len(rem))
            track[:e_idx] = rem[:e_idx]

        mix_wav = mp4_path + ".mix.wav"
        with wave.open(mix_wav, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(CALIB_SR)
            wf.writeframes(np.clip(track * 32767.0, -32768, 32767).astype(np.int16).tobytes())

        subprocess.check_call([
            "ffmpeg", "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{w}x{h}", "-r", str(fps), "-i", raw_vid,
            "-i", mix_wav,
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18",
            "-c:a", "aac", "-ar", str(CALIB_SR), "-b:a", "192k",
            "-shortest", mp4_path,
        ])
        if os.path.exists(mix_wav):
            os.remove(mix_wav)

        # Decode video back from encoded MP4 to locate actual bright frame
        dec_v = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", mp4_path,
            "-f", "rawvideo", "-pix_fmt", "gray", "-",
        ])
        v_arr = np.frombuffer(dec_v, dtype=np.uint8).reshape(-1, h, w)
        frame_means = v_arr.mean(axis=(1, 2))
        measured_flash_f = int(np.argmax(frame_means))

        # Decode AAC audio back from encoded MP4 to locate actual sample peak
        dec_a = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", mp4_path,
            "-ac", "1", "-ar", str(CALIB_SR), "-f", "f32le", "-",
        ])
        a_arr = np.frombuffer(dec_a, dtype=np.float32)
        measured_peak_ms = float(np.argmax(np.abs(a_arr))) * 1000.0 / CALIB_SR
        return measured_flash_f, round(measured_peak_ms, 2)

    try:
        # Step 1: Uncompensated pipeline probe (`pipeline_comp_ms = 0`) to measure AAC priming drift empirically
        probe_mp4 = os.path.join(out_dir, "_calib_probe_uncomp.mp4")
        probe_f, probe_peak_ms = _mux_test_mp4(probe_mp4, pipeline_comp_ms=0.0)
        measured_pipeline_offset_ms = round(probe_peak_ms - (probe_f * frame_ms), 2)
        if os.path.exists(probe_mp4):
            os.remove(probe_mp4)

        # Step 2: Render final calibrated MP4 applying measured `output_pipeline_offset_ms`
        calib_mp4 = os.path.join(out_dir, "sync_calibration_verified.mp4")
        final_f, final_peak_ms = _mux_test_mp4(calib_mp4, pipeline_comp_ms=measured_pipeline_offset_ms)
        visual_flash_ms = round(final_f * frame_ms, 2)
        residual_ms = round(final_peak_ms - visual_flash_ms, 2)
        residual_frames = round(abs(residual_ms) / frame_ms, 3)

        report = {
            "ok": residual_frames <= 1.0,
            "fps": fps,
            "frame_duration_ms": round(frame_ms, 3),
            "target_flash_frame": target_flash_frame,
            "measured_flash_frame": final_f,
            "sfx_sync_anchor_ms": sfx_sync_anchor_ms,
            "measured_aac_pipeline_offset_ms": measured_pipeline_offset_ms,
            "measured_visual_flash_ms": visual_flash_ms,
            "measured_audio_peak_ms": final_peak_ms,
            "residual_sync_error_ms": residual_ms,
            "residual_sync_error_frames": residual_frames,
            "calibration_mp4": calib_mp4,
            "pipeline_signature": f"ffmpeg-libx264-aac-{CALIB_SR}hz-mp4",
        }
        write_json_atomic(os.path.join(out_dir, "sync_calibration_report.json"), report)
        return report
    finally:
        if os.path.exists(raw_vid):
            os.remove(raw_vid)
