"""Event-driven automatic SFX planner, deterministic selector, anchor-synced mixer,
and natural-language feedback processor for ecom-tvc-studio.

Design principles:
  - Shares exact scene/animation timestamps from `cfg` (no duplicated timing constants).
  - Restrained by default: triggers on meaningful visual events (major transitions,
    product reveal, badges/cards, emphasis reveals, finale, CTA arrow, explicit real actions).
  - Deterministic & reproducible: repeated renders reuse locked selections unless
    scenes, preferences, or library availability change.
  - Anchor-synced mixing: aligns each asset's perceptual `sync_anchor` (onset or peak)
    directly to `target_time`, with pre-roll/tail clamping, overlap ducking, and VO clarity ducking.
  - Honest fallback: missing library/assets are logged explicitly in `out/sfx_plan.json`
    instead of silently faking completion.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
from typing import Any

import numpy as np

from engine.sfx_library import load_sfx_library

CN_NUM_MAP = {
    "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
    "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
}

# Restrained default gains (kept subordinate to narration clarity)
DEFAULT_EVENT_GAINS = {
    "transition": 0.24,
    "transition_reveal": 0.30,
    "text_card": 0.22,
    "emphasis": 0.25,
    "action": 0.26,
    "ambience": 0.08,
    "ending": 0.26,
    "cta": 0.26,
}

EVENT_TO_CATEGORY = {
    "transition": "transition",
    "transition_reveal": "transition",
    "text_card": "text_card",
    "emphasis": "emphasis",
    "action": "action",
    "ambience": "ambience",
    "ending": "ending",
    "cta": "text_card",
}


def _load_stereo_at_sr(path: str, sr: int) -> np.ndarray:
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", path,
        "-ac", "2", "-ar", str(sr), "-f", "f32le", "-",
    ])
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()


def _extract_raw_events(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Derive visual/narrative SFX events directly from project.json scenes & animation cues."""
    scenes = cfg.get("scenes") or []
    prefs = (cfg.get("audio") or {}).get("sfx_prefs") or {}
    trans_density = str(prefs.get("transition_density") or "normal").lower()
    enable_ambience = bool(prefs.get("enable_ambience", False))
    muted_scenes = set(prefs.get("muted_scenes") or [])

    events: list[dict[str, Any]] = []
    seen_major_types: set[str] = set()

    for idx, sc in enumerate(scenes):
        sid = str(sc.get("id") or f"s{idx + 1:02d}")
        if sid in muted_scenes:
            continue
        st = float(sc.get("start", 0.0))
        en = float(sc.get("end", st + 3.0))
        dur = max(0.3, en - st)
        stype = str(sc.get("type") or "custom_card")
        trans_in = str(sc.get("trans_in") or ("none" if idx == 0 else "dissolve"))
        vp_mode = str(sc.get("vp_mode") or "clip")
        sub_style = str(sc.get("sub_style") or "")
        prev_type = str(scenes[idx - 1].get("type") or "") if idx > 0 else ""

        # 1. Scene transitions (restrained: prioritize optical_flash, whip_zoom, or chapter shifts)
        if idx > 0 and trans_in != "none":
            is_chapter_shift = (stype != prev_type) or (trans_in in ("optical_flash", "whip_zoom"))
            allow_trans = (
                trans_density == "high"
                or (trans_density == "normal" and (is_chapter_shift or idx % 2 == 1))
                or (trans_density in ("low", "major_only") and trans_in in ("optical_flash", "whip_zoom"))
            )
            if allow_trans:
                ev_type = "transition_reveal" if trans_in == "optical_flash" else "transition"
                want_tags = ["optical_flash", "reveal", "warm"] if trans_in == "optical_flash" else (
                    ["whip_zoom", "fast", "clean"] if trans_in == "whip_zoom" else ["soft", "air", "organic"]
                )
                events.append({
                    "event_id": f"{sid}_trans",
                    "scene_id": sid,
                    "event_type": ev_type,
                    "trigger_source": f"scene.trans_in={trans_in}",
                    "target_time": round(st, 3),
                    "preferred_tags": want_tags,
                    "max_dur": min(1.1, max(0.35, dur * 0.45)),
                    "required": False,
                })

        # 2. Text / card / badge / animation cues (shared directly from scene animation config)
        if sc.get("counter_badge"):
            events.append({
                "event_id": f"{sid}_counter",
                "scene_id": sid,
                "event_type": "text_card",
                "trigger_source": "scene.counter_badge",
                "target_time": round(st + 0.18, 3),
                "preferred_tags": ["soft", "clean", "card", "badge"],
                "max_dur": 0.65,
                "required": False,
            })

        if sc.get("pip_loupe"):
            events.append({
                "event_id": f"{sid}_loupe",
                "scene_id": sid,
                "event_type": "text_card",
                "trigger_source": "scene.pip_loupe",
                "target_time": round(st + 0.25, 3),
                "preferred_tags": ["clean", "pop", "card"],
                "max_dur": 0.60,
                "required": False,
            })

        if sub_style == "pain_stomp3":
            stomp_cues = sc.get("stomp_cues") or [0.16, 1.05, 1.95]
            for ci, dt_s in enumerate(stomp_cues[:3]):
                events.append({
                    "event_id": f"{sid}_stomp_{ci + 1}",
                    "scene_id": sid,
                    "event_type": "emphasis",
                    "trigger_source": f"scene.stomp_cues[{ci}]",
                    "target_time": round(st + float(dt_s), 3),
                    "preferred_tags": ["low", "organic", "tension", "pain_hook"],
                    "max_dur": 0.65,
                    "required": False,
                })

        if vp_mode in ("coverflow3", "split3") or stype == "orbit_cards":
            fcues = sc.get("focus_cues") or [0.10, dur * 0.36, dur * 0.64]
            for ci, dt_f in enumerate(fcues[:3]):
                events.append({
                    "event_id": f"{sid}_orbit_{ci + 1}",
                    "scene_id": sid,
                    "event_type": "text_card",
                    "trigger_source": f"scene.focus_cues[{ci}]",
                    "target_time": round(st + float(dt_f), 3),
                    "preferred_tags": ["soft", "card", "explainer"],
                    "max_dur": 0.55,
                    "required": False,
                })

        # 3. Key narrative emphasis (restrained: at most 1 per key proof/data scene if no counter_badge)
        if stype in ("proof_spec", "data_hud") and not sc.get("counter_badge"):
            # Anchor to first highlight sub_cue if present, else scene + 0.45s
            cue_t = st + 0.45
            cues = sc.get("sub_cues") or []
            kws = sc.get("sub_keywords") or []
            if cues and kws:
                for c in cues:
                    if any(kw in str(c.get("text", "")) for kw in kws):
                        cue_t = st + float(c.get("t", 0.45))
                        break
            events.append({
                "event_id": f"{sid}_emphasis",
                "scene_id": sid,
                "event_type": "emphasis",
                "trigger_source": f"scene.type={stype}",
                "target_time": round(cue_t, 3),
                "preferred_tags": ["warm", "soft", "clean", "proof" if stype == "proof_spec" else "data"],
                "max_dur": 0.90,
                "required": False,
            })

        # 4. Explicit real-world visual actions (never hallucinated solely from subtitle words)
        for ai, act in enumerate(sc.get("sfx_actions") or []):
            if not isinstance(act, dict):
                continue
            at = st + float(act.get("t", 0.3))
            act_tags = list(act.get("tags") or [])
            if act.get("action"):
                act_tags.append(str(act["action"]))
            events.append({
                "event_id": f"{sid}_action_{ai + 1}",
                "scene_id": sid,
                "event_type": "action",
                "trigger_source": f"scene.sfx_actions[{ai}]:{act.get('action', 'foley')}",
                "target_time": round(at, 3),
                "preferred_tags": act_tags or ["organic", "foley"],
                "max_dur": float(act.get("max_dur", 1.8)),
                "required": bool(act.get("required", True)),
            })

        # 5. Optional ambience bed (only when explicitly enabled or scene specifies ambience)
        if sc.get("ambience") or (enable_ambience and idx == 0):
            amb_tags = [str(sc.get("ambience"))] if sc.get("ambience") else ["organic", "soft", "calm"]
            events.append({
                "event_id": f"{sid}_ambience",
                "scene_id": sid,
                "event_type": "ambience",
                "trigger_source": "scene.ambience" if sc.get("ambience") else "sfx_prefs.enable_ambience",
                "target_time": round(st, 3),
                "preferred_tags": amb_tags,
                "max_dur": dur if sc.get("ambience") else float(cfg.get("duration", en)),
                "required": False,
            })

        # 6. Ending / brand finale chime
        if stype == "brand_finale" or idx == len(scenes) - 1:
            if "ending" not in seen_major_types:
                seen_major_types.add("ending")
                events.append({
                    "event_id": f"{sid}_ending",
                    "scene_id": sid,
                    "event_type": "ending",
                    "trigger_source": "scene.brand_finale",
                    "target_time": round(st + 0.15, 3),
                    "preferred_tags": ["warm", "soft", "chime", "finale"],
                    "max_dur": min(2.0, dur * 0.7),
                    "required": False,
                })

    # 7. CTA bottom-left arrow pop (shared directly with cfg.cta_arrow / cfg.cta_arrow_start)
    cta_mode = cfg.get("cta_arrow")
    if cta_mode and scenes:
        if cta_mode == "finale_only" or (cta_mode is True and cfg.get("cta_arrow_start") is None):
            cta_sc = scenes[-1]
            cta_t = float(cta_sc.get("start", 0.0))
            cta_sid = str(cta_sc.get("id", f"s{len(scenes):02d}"))
        else:
            cta_t = float(cfg.get("cta_arrow_start", 0.0))
            cta_sid = str(scenes[-1].get("id", "s01"))
            for sc in scenes:
                if float(sc.get("start", 0.0)) <= cta_t < float(sc.get("end", 999.0)):
                    cta_sid = str(sc.get("id", cta_sid))
                    break
        if cta_sid not in muted_scenes:
            # Avoid duplicating ending chime at exact same timestamp; place crisp CTA pop slightly offset
            events.append({
                "event_id": f"{cta_sid}_cta_arrow",
                "scene_id": cta_sid,
                "event_type": "cta",
                "trigger_source": f"cfg.cta_arrow={cta_mode}",
                "target_time": round(cta_t, 3),
                "preferred_tags": ["cta", "soft", "explainer", "pop"],
                "max_dur": 0.65,
                "required": False,
            })

    events.sort(key=lambda e: (e["target_time"], e["event_id"]))
    return events


def _score_candidate(
    asset: dict[str, Any],
    event: dict[str, Any],
    prefs: dict[str, Any],
    scene_ov: dict[str, Any],
    last_used_in_cat: str | None,
) -> tuple[float, list[str]]:
    """Score a verified library asset for a given event with deterministic tie-breaking."""
    score = 10.0
    reasons: list[str] = []

    a_tags = set(str(t).lower() for t in (asset.get("tags") or []))
    a_tex = str(asset.get("texture") or "").lower()
    a_int = str(asset.get("intensity") or "medium").lower()
    a_tags.add(a_tex)

    # Event semantic tag match
    ev_tags = [str(t).lower() for t in (event.get("preferred_tags") or [])]
    matched = [t for t in ev_tags if t in a_tags]
    if matched:
        score += 4.0 * len(matched)
        reasons.append(f"tags:{','.join(matched[:3])}")

    # Project-level style preferences (from natural-language feedback)
    for p_tag in (prefs.get("style_prefer") or []):
        if str(p_tag).lower() in a_tags:
            score += 5.0
            reasons.append(f"prefer:{p_tag}")
    for av_tag in (prefs.get("style_avoid") or []):
        if str(av_tag).lower() in a_tags:
            score -= 12.0
            reasons.append(f"avoid:{av_tag}")

    # Scene-level override preference (e.g. "第三幕换个柔一点的")
    ov_tex = str(scene_ov.get("texture") or "").lower()
    if ov_tex:
        if ov_tex in a_tags or a_tex == ov_tex:
            score += 9.0
            reasons.append(f"scene_texture:{ov_tex}")
        if ov_tex == "soft" and a_int == "low":
            score += 4.0
    if scene_ov.get("avoid_asset_id") and asset.get("id") == scene_ov.get("avoid_asset_id"):
        score -= 20.0
        reasons.append("avoid_prev_scene_asset")

    # Duration suitability (prefer clips whose active span fits neatly)
    active_dur = max(0.05, float(asset.get("active_end", asset.get("duration", 1.0))) - float(asset.get("active_start", 0.0)))
    max_d = float(event.get("max_dur", 1.2))
    if active_dur <= max_d * 1.35:
        score += 2.0
    else:
        score -= 1.5

    # Anti-repetition: strongly penalize exact same asset on adjacent events in same category
    if last_used_in_cat and asset.get("id") == last_used_in_cat:
        score -= 7.5
        reasons.append("anti_repeat_penalty")

    return round(score, 2), reasons


def plan_sfx_events(
    project_dir: str,
    cfg: dict[str, Any],
    repo_root: str,
    save_plan: bool = True,
) -> dict[str, Any]:
    """Build deterministic, traceable SFX event plan and persist `out/sfx_plan.json`."""
    lib = load_sfx_library(repo_root)
    assets = lib.get("assets") or []
    by_id = {a["id"]: a for a in assets}
    by_cat: dict[str, list[dict[str, Any]]] = {}
    for a in assets:
        by_cat.setdefault(a["category"], []).append(a)
    for cat_list in by_cat.values():
        cat_list.sort(key=lambda x: x["id"])

    prefs = (cfg.get("audio") or {}).get("sfx_prefs") or {}
    scene_overrides = prefs.get("scene_overrides") or {}
    locked = prefs.get("locked_selections") or {}
    emph_scale = float(prefs.get("emphasis_gain_scale", 1.0))
    trans_scale = float(prefs.get("transition_gain_scale", 1.0))

    raw_events = _extract_raw_events(cfg)
    planned: list[dict[str, Any]] = []
    last_by_cat: dict[str, str] = {}
    gaps: list[dict[str, Any]] = []

    for ev in raw_events:
        eid = ev["event_id"]
        sid = ev["scene_id"]
        etype = ev["event_type"]
        cat = EVENT_TO_CATEGORY.get(etype, "text_card")
        scene_ov = scene_overrides.get(sid) or {}

        if scene_ov.get("mute"):
            planned.append({
                **ev,
                "status": "muted_by_override",
                "asset_id": None,
                "selection_reason": "scene override muted",
                "fallback_reason": "",
            })
            continue

        chosen: dict[str, Any] | None = None
        reason = ""
        fallback = ""

        # Priority 1: Explicit scene asset_id override
        ov_aid = scene_ov.get("asset_id")
        if ov_aid and ov_aid in by_id:
            chosen = by_id[ov_aid]
            reason = f"scene_override:{ov_aid}"
        # Priority 2: Locked reproducible selection (if still valid & not invalidated by avoid rules)
        elif eid in locked and locked[eid] in by_id and not scene_ov.get("force_reselect"):
            cand = by_id[locked[eid]]
            c_tags = set(str(t).lower() for t in (cand.get("tags") or [])) | {str(cand.get("texture", "")).lower()}
            avoid_hit = any(str(av).lower() in c_tags for av in (prefs.get("style_avoid") or []))
            if not avoid_hit and cand.get("id") != scene_ov.get("avoid_asset_id"):
                chosen = cand
                reason = "locked_reproducible_selection"

        # Priority 3: Score verified local candidates
        if chosen is None:
            cands = by_cat.get(cat) or []
            if cands:
                scored = []
                for c in cands:
                    sc_val, sc_reasons = _score_candidate(c, ev, prefs, scene_ov, last_by_cat.get(cat))
                    # Deterministic tie-breaker via hash of (project_id, event_id, asset_id)
                    tie = int(hashlib.md5(f"{cfg.get('project_id','')}:{eid}:{c['id']}".encode()).hexdigest()[:6], 16) / 1e7
                    scored.append((sc_val + tie, sc_val, sc_reasons, c))
                scored.sort(key=lambda x: x[0], reverse=True)
                best_tie, best_raw, best_reasons, best_asset = scored[0]
                if best_raw >= 0.0:
                    chosen = best_asset
                    reason = "; ".join(best_reasons) if best_reasons else f"category_match:{cat}"
                else:
                    fallback = f"all candidates rejected by style_avoid ({prefs.get('style_avoid')})"
            else:
                fallback = f"no verified local assets in category '{cat}'"

        if chosen is None:
            status = "missing_required" if ev.get("required") else "skipped_no_match"
            gaps.append({"event_id": eid, "scene_id": sid, "category": cat, "required": bool(ev.get("required")), "reason": fallback})
            planned.append({
                **ev,
                "status": status,
                "asset_id": None,
                "selection_reason": "",
                "fallback_reason": fallback,
            })
            continue

        last_by_cat[cat] = chosen["id"]
        a_start = float(chosen.get("active_start", 0.0))
        a_end = float(chosen.get("active_end", chosen.get("duration", 1.0)))
        max_d = float(ev.get("max_dur", 1.2))
        trim_start = a_start
        trim_end = min(a_end, trim_start + max_d)
        anchor = float(chosen.get("sync_anchor", trim_start))
        if anchor < trim_start or anchor > trim_end:
            anchor = trim_start

        base_gain = DEFAULT_EVENT_GAINS.get(etype, 0.24)
        if etype == "emphasis":
            base_gain *= emph_scale
        elif etype in ("transition", "transition_reveal"):
            base_gain *= trans_scale
        if scene_ov.get("gain_scale") is not None:
            base_gain *= float(scene_ov["gain_scale"])

        fade_in = 0.015 if etype != "ambience" else 0.35
        fade_out = 0.08 if etype != "ambience" else 0.45

        planned.append({
            "event_id": eid,
            "scene_id": sid,
            "event_type": etype,
            "category": cat,
            "trigger_source": ev["trigger_source"],
            "target_time": ev["target_time"],
            "asset_id": chosen["id"],
            "asset_title": chosen.get("title", chosen["id"]),
            "asset_path": chosen.get("processed_path", ""),
            "license_name": chosen.get("license_name", ""),
            "trim_start": round(trim_start, 3),
            "trim_end": round(trim_end, 3),
            "sync_anchor": round(anchor, 3),
            "gain": round(base_gain, 3),
            "fade_in": fade_in,
            "fade_out": fade_out,
            "selection_reason": reason,
            "fallback_reason": "",
            "status": "selected",
        })

    plan_doc = {
        "project_id": cfg.get("project_id", ""),
        "library_ok": lib.get("ok", False),
        "library_available_count": lib.get("available_count", 0),
        "library_missing_ids": lib.get("missing_ids", []),
        "prefs_applied": prefs,
        "event_count": len(planned),
        "selected_count": sum(1 for p in planned if p["status"] == "selected"),
        "gap_count": len(gaps),
        "gaps": gaps,
        "events": planned,
    }

    if save_plan and project_dir:
        out_path = os.path.join(project_dir, "out", "sfx_plan.json")
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(plan_doc, f, ensure_ascii=False, indent=2)
        plan_doc["plan_path"] = out_path

    return plan_doc


def render_sfx_bed(
    project_dir: str,
    cfg: dict[str, Any],
    repo_root: str,
    target_n: int,
    sr: int,
    sfx_scale: float = 1.0,
    vo_duck_mask: np.ndarray | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Render anchor-synced SFX stereo track from local library with overlap & VO clarity control."""
    bed = np.zeros((target_n, 2), dtype=np.float32)
    plan = plan_sfx_events(project_dir, cfg, repo_root, save_plan=True)

    if not plan["library_ok"]:
        return bed, plan

    # Track per-sample active event count to prevent harsh pileups
    overlap_cnt = np.zeros(target_n, dtype=np.float32)
    target_dur = target_n / float(sr)
    missing_runtime: list[str] = []

    for ev in plan["events"]:
        if ev.get("status") != "selected" or not ev.get("asset_path"):
            continue
        abs_wav = os.path.join(repo_root, ev["asset_path"])
        if not os.path.exists(abs_wav):
            ev["status"] = "missing_file_runtime"
            ev["fallback_reason"] = f"file missing at render time: {ev['asset_path']}"
            missing_runtime.append(ev["event_id"])
            continue

        arr = _load_stereo_at_sr(abs_wav, sr)
        t0_c = float(ev["trim_start"])
        t1_c = float(ev["trim_end"])
        i0_c = max(0, int(round(t0_c * sr)))
        i1_c = min(len(arr), int(round(t1_c * sr)))
        if i1_c <= i0_c + 16:
            continue
        clip = arr[i0_c:i1_c].copy()

        # Normalize peak of raw SFX clip cleanly to -1.5 dBFS before applying intentional restrained gain
        pk = float(np.max(np.abs(clip))) + 1e-8
        clip = clip / pk * 0.84

        # Apply smooth fade-in and fade-out
        fi_n = min(len(clip) // 3, max(1, int(float(ev["fade_in"]) * sr)))
        fo_n = min(len(clip) // 2, max(1, int(float(ev["fade_out"]) * sr)))
        if fi_n > 1:
            clip[:fi_n] *= np.linspace(0.0, 1.0, fi_n, dtype=np.float32)[:, None]
        if fo_n > 1:
            clip[-fo_n:] *= np.linspace(1.0, 0.0, fo_n, dtype=np.float32)[:, None]

        # Align perceptual sync_anchor to event target_time!
        anchor_offset = max(0.0, float(ev["sync_anchor"]) - t0_c)
        place_t = float(ev["target_time"]) - anchor_offset
        dst_i0 = int(round(place_t * sr))

        # Clamp cleanly if pre-roll starts before t=0
        if dst_i0 < 0:
            cut = -dst_i0
            if cut >= len(clip):
                continue
            clip = clip[cut:]
            # Re-apply micro fade-in at t=0 to prevent click
            mfi = min(len(clip), int(0.012 * sr))
            if mfi > 1:
                clip[:mfi] *= np.linspace(0.0, 1.0, mfi, dtype=np.float32)[:, None]
            dst_i0 = 0

        # Clamp cleanly if tail extends past end of video
        if dst_i0 >= target_n:
            continue
        avail = target_n - dst_i0
        if len(clip) > avail:
            clip = clip[:avail]
            mfo = min(len(clip), int(0.06 * sr))
            if mfo > 1:
                clip[-mfo:] *= np.linspace(1.0, 0.0, mfo, dtype=np.float32)[:, None]

        dst_i1 = dst_i0 + len(clip)
        gain = float(ev["gain"]) * float(sfx_scale)

        # Gentle overlap attenuation if another SFX already occupies this window
        existing_ov = float(np.mean(overlap_cnt[dst_i0:dst_i1])) if dst_i1 > dst_i0 else 0.0
        if existing_ov > 0.35:
            gain *= 0.78

        # Narration clarity first: duck SFX gently where VO is active
        if vo_duck_mask is not None and len(vo_duck_mask) >= dst_i1:
            local_vo = float(np.mean(vo_duck_mask[dst_i0:dst_i1]))
            if local_vo > 0.2:
                # Duck stronger for ambience/emphasis, gentler for short crisp transitions
                duck_factor = 0.55 if ev["event_type"] == "ambience" else (0.72 if ev["event_type"] == "emphasis" else 0.80)
                gain *= (1.0 - (1.0 - duck_factor) * min(1.0, local_vo))

        bed[dst_i0:dst_i1] += clip * gain
        overlap_cnt[dst_i0:dst_i1] += 1.0
        ev["placed_start"] = round(dst_i0 / float(sr), 3)
        ev["placed_end"] = round(dst_i1 / float(sr), 3)
        ev["effective_gain"] = round(gain, 3)

    if missing_runtime and plan.get("plan_path"):
        plan["missing_runtime"] = missing_runtime
        with open(plan["plan_path"], "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=2)

    # Soft limiter on SFX bus to guarantee zero harsh clipping
    pk_bed = float(np.max(np.abs(bed))) if len(bed) else 0.0
    if pk_bed > 0.88:
        bed *= (0.88 / pk_bed)

    return bed, plan


def _parse_scene_index(text: str) -> int | None:
    m = re.search(r"第\s*([0-9]+|[一二两三四五六七八九十])\s*[幕镜段]", text)
    if not m:
        m2 = re.search(r"\bs0?([0-9]+)\b", text, re.I)
        if m2:
            return int(m2.group(1))
        return None
    tok = m.group(1)
    if tok.isdigit():
        return int(tok)
    return CN_NUM_MAP.get(tok)


def apply_sfx_feedback(
    project_dir: str,
    cfg: dict[str, Any],
    feedback_text: str,
    repo_root: str,
) -> dict[str, Any]:
    """Translate one-sentence user feedback into persistent `cfg['audio']['sfx_prefs']` overrides."""
    fb = str(feedback_text or "").strip()
    audio_cfg = cfg.setdefault("audio", {})
    prefs = audio_cfg.setdefault("sfx_prefs", {})
    prefs.setdefault("style_prefer", [])
    prefs.setdefault("style_avoid", [])
    prefs.setdefault("scene_overrides", {})
    prefs.setdefault("locked_selections", {})
    prefs.setdefault("feedback_history", [])

    # Load previous plan so we can lock approved choices or avoid a rejected scene's current asset
    prev_plan_path = os.path.join(project_dir, "out", "sfx_plan.json")
    prev_plan = None
    if os.path.exists(prev_plan_path):
        with open(prev_plan_path, "r", encoding="utf-8") as f:
            prev_plan = json.load(f)

    actions_taken: list[str] = []
    scenes = cfg.get("scenes") or []

    # 1. "太像游戏了" / 电子感太重
    if any(k in fb for k in ("游戏", "电子", "卡通", "八位", "廉价")):
        for tag in ("game", "electronic", "bright"):
            if tag not in prefs["style_avoid"]:
                prefs["style_avoid"].append(tag)
        for tag in ("organic", "soft", "warm"):
            if tag not in prefs["style_prefer"]:
                prefs["style_prefer"].append(tag)
        # Unlock events whose previous asset hits avoided tags
        prefs["locked_selections"] = {}
        actions_taken.append("降低电子/游戏音色优先级，优先选择自然材质与柔和低存在感音色")

    # 2. "转场太密" / 转场太多
    if any(k in fb for k in ("转场太密", "转场太多", "切镜太吵", "少一点转场")):
        prefs["transition_density"] = "major_only"
        prefs["transition_gain_scale"] = min(float(prefs.get("transition_gain_scale", 1.0)), 0.85)
        actions_taken.append("将转场音密度降为 major_only（仅保留重大章节/闪白与快推转场）")

    # 3. "强调音太重，盖住人声" / 太响
    if any(k in fb for k in ("强调音太重", "盖住人声", "太响", "太重", "压人声", "小声一点")):
        prefs["emphasis_gain_scale"] = round(float(prefs.get("emphasis_gain_scale", 1.0)) * 0.68, 2)
        audio_cfg["sfx_scale"] = round(max(0.45, float(audio_cfg.get("sfx_scale", 0.95)) * 0.82), 2)
        actions_taken.append(f"下调强调音增益至 {prefs['emphasis_gain_scale']}x，总音效缩放调至 {audio_cfg['sfx_scale']}x 以确保人声清晰")

    # 4. 针对某一幕的局部替换（如 "第三幕换个柔一点的" / "第2镜静音"）
    sc_idx = _parse_scene_index(fb)
    if sc_idx is not None and 1 <= sc_idx <= len(scenes):
        target_sid = str(scenes[sc_idx - 1].get("id") or f"s{sc_idx:02d}")
        # Lock all OTHER scenes' current selections so only this scene changes!
        if prev_plan:
            for ev in prev_plan.get("events") or []:
                if ev.get("status") == "selected" and ev.get("scene_id") != target_sid and ev.get("asset_id"):
                    prefs["locked_selections"][ev["event_id"]] = ev["asset_id"]
        ov = prefs["scene_overrides"].setdefault(target_sid, {})
        if any(k in fb for k in ("静音", "去掉", "不要声音", "关掉")):
            ov["mute"] = True
            actions_taken.append(f"仅静音 {target_sid}，其余镜头保持不变")
        else:
            if any(k in fb for k in ("柔", "轻", "温和", "克制")):
                ov["texture"] = "soft"
                ov["gain_scale"] = 0.78
            elif any(k in fb for k in ("亮", "清脆", "醒目")):
                ov["texture"] = "bright"
            # Avoid the previously chosen asset in this scene so it truly swaps to another candidate
            if prev_plan:
                for ev in prev_plan.get("events") or []:
                    if ev.get("scene_id") == target_sid and ev.get("asset_id"):
                        ov["avoid_asset_id"] = ev["asset_id"]
                        prefs["locked_selections"].pop(ev["event_id"], None)
            ov["force_reselect"] = True
            actions_taken.append(f"仅替换 {target_sid} 为更贴合反馈的候选音色，锁定其余镜头已认可结果")

    # 5. "这一版声音风格可以，以后这个项目沿用"
    if any(k in fb for k in ("沿用", "可以", "满意", "锁死", "保留这版")):
        if prev_plan:
            for ev in prev_plan.get("events") or []:
                if ev.get("status") == "selected" and ev.get("asset_id"):
                    prefs["locked_selections"][ev["event_id"]] = ev["asset_id"]
        prefs["approved"] = True
        actions_taken.append("已锁定当前项目音效偏好与各事件选材，后续重渲将稳定沿用")

    if not actions_taken:
        actions_taken.append("已记录自然语言偏好备注（未触发自动规则，可更具体说明目标镜头或声音感受）")

    prefs["feedback_history"].append({"text": fb, "actions": actions_taken})
    new_plan = plan_sfx_events(project_dir, cfg, repo_root, save_plan=True)

    # Clear one-shot force_reselect flags after replanning
    for ov in prefs["scene_overrides"].values():
        ov.pop("force_reselect", None)

    return {
        "feedback": fb,
        "actions_taken": actions_taken,
        "prefs": prefs,
        "selected_count": new_plan["selected_count"],
        "plan_path": new_plan.get("plan_path", ""),
    }
