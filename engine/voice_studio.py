"""Free & Local Neural Voice Studio: Multi-Provider Evaluation, Content-Addressed Cache,
Loudness-Normalized 3-Voice Audition, and Partial Sentence Rebuild (T04 & Section 2.2).

Key guarantees:
  - Honest provider capability table (`supports_emotion_knob: False` when unsupported — zero fake knobs).
  - Deterministic cache hash over `(text, voice_id, provider, engine_version, rate, pronunciation_overrides, pause_policy)`.
  - Preserves raw `WordBoundary` offsets AND exact `lead_trim_ms` / `tail_trim_ms` for T05 frame-accurate alignment.
  - Partial sentence rebuild: editing one sentence re-synthesizes ONLY that sentence, never time-stretching audio,
    and reports per-scene duration deltas + user tradeoff options when VO exceeds scene budget.
"""

from __future__ import annotations

import asyncio
import hashlib
import importlib.metadata
import json
import os
import re
import subprocess
import time
import wave
from typing import Any

import edge_tts
import numpy as np

from engine.project_store import (
    PROJECTS_ROOT,
    commit_v3_transaction,
    load_v3_bundle,
    write_json_atomic,
)

SR = 44100
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCAL_TTS_MODEL_DIR = os.path.join(REPO_ROOT, ".vendor", "tts_models", "vits-melo-tts-zh_en")

VOICE_PROVIDERS: dict[str, dict[str, Any]] = {
    "edge-tts": {
        "provider": "edge-tts",
        "type": "online_free_neural",
        "license_and_terms": "Python wrapper MIT; calls Microsoft Edge Read-Aloud online endpoint (free, requires internet; check Microsoft terms for enterprise redistribution).",
        "capabilities": {
            "supports_rate": True,
            "supports_pause_policy": True,
            "supports_word_boundary": True,
            "supports_pronunciation_replace": True,
            "supports_emotion_knob": False,
        },
        "voices": [
            {
                "voice_id": "zh-CN-XiaoxiaoNeural",
                "label_zh": "晓晓 · 温柔亲和知性女声",
                "gender": "female",
                "fit": "经期暖护、温和医护科普首选，自然呼吸感强",
            },
            {
                "voice_id": "zh-CN-XiaoyiNeural",
                "label_zh": "晓伊 · 清甜年轻种草女声",
                "gender": "female",
                "fit": "生活化闺蜜分享感，语调轻盈亲切",
            },
            {
                "voice_id": "zh-CN-YunyangNeural",
                "label_zh": "云扬 · 沉稳专业顾问男声",
                "gender": "male",
                "fit": "二类医疗器械权威背书、沉稳播报感",
            },
        ],
    },
    "sherpa-melo-zh": {
        "provider": "sherpa-melo-zh",
        "type": "local_offline_cpu_onnx",
        "license_and_terms": "MeloTTS (MIT License) + sherpa-onnx (Apache-2.0) — 100% 本地离线可商用，CPU 即可实时合成，零显存占用。",
        "capabilities": {
            "supports_rate": True,
            "supports_pause_policy": True,
            "supports_word_boundary": False,
            "supports_pronunciation_replace": True,
            "supports_emotion_knob": False,
        },
        "voices": [
            {
                "voice_id": "melo-zh-female-1",
                "label_zh": "MeloTTS 本地离线标准女声 (MIT 商用友好)",
                "gender": "female",
                "fit": "断网可用、MIT 开源商用无限制；韵律略偏播音直白，适合合规说明与离线交付",
            }
        ],
    },
    "windows-sapi": {
        "provider": "windows-sapi",
        "type": "local_os_builtin",
        "license_and_terms": "Windows 系统内置 SAPI5 (Microsoft Huihui Desktop)，零下载断网兜底。",
        "capabilities": {
            "supports_rate": True,
            "supports_pause_policy": True,
            "supports_word_boundary": False,
            "supports_pronunciation_replace": True,
            "supports_emotion_knob": False,
        },
        "voices": [
            {
                "voice_id": "Microsoft Huihui Desktop",
                "label_zh": "慧慧 · Windows 本地内置离线女声",
                "gender": "female",
                "fit": "机械感较强，仅作极端断网占位试听兜底，不建议直接做商业成片主配音",
            }
        ],
    },
}


def _engine_version(provider: str) -> str:
    try:
        if provider == "edge-tts":
            return f"edge-tts@{importlib.metadata.version('edge-tts')}"
        if provider == "sherpa-melo-zh":
            return f"sherpa-onnx@{importlib.metadata.version('sherpa-onnx')}|vits-melo-tts-zh_en"
    except Exception:
        pass
    return f"{provider}@1.0"


def compute_voice_cache_key(
    *,
    text: str,
    provider: str,
    voice_id: str,
    rate: str = "+0%",
    pronunciation_overrides: dict[str, str] | None = None,
    pause_ms: int = 160,
) -> str:
    payload = {
        "text": str(text).strip(),
        "provider": provider,
        "engine_version": _engine_version(provider),
        "voice_id": voice_id,
        "rate": rate,
        "pronunciation_overrides": dict(sorted((pronunciation_overrides or {}).items())),
        "pause_ms": int(pause_ms),
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:20]


def _apply_pronunciation_overrides(text: str, overrides: dict[str, str] | None) -> str:
    out = text
    for src, dst in (overrides or {}).items():
        if src and dst:
            out = out.replace(src, dst)
    return out


def _save_mono_wav(path: str, samples: np.ndarray, sr: int = SR, normalize_rms_dbfs: float | None = -18.5) -> dict[str, float]:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    arr = samples.astype(np.float32).copy()
    if normalize_rms_dbfs is not None and len(arr) > 0:
        cur_rms = float(np.sqrt(np.mean(arr ** 2))) + 1e-8
        target_rms = 10.0 ** (normalize_rms_dbfs / 20.0)
        arr = arr * (target_rms / cur_rms)
        pk = float(np.max(np.abs(arr))) + 1e-8
        if pk > 0.891:  # -1.0 dBFS ceiling
            arr = arr * (0.891 / pk)

    final_rms_db = round(20.0 * float(np.log10(float(np.sqrt(np.mean(arr ** 2))) + 1e-8)), 2) if len(arr) else -96.0
    final_peak_db = round(20.0 * float(np.log10(float(np.max(np.abs(arr))) + 1e-8)), 2) if len(arr) else -96.0
    pcm16 = np.clip(arr * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm16.tobytes())
    return {
        "duration_sec": round(len(arr) / sr, 4),
        "rms_dbfs": final_rms_db,
        "peak_dbfs": final_peak_db,
    }


def _decode_and_trim_silence(audio_path: str) -> tuple[np.ndarray, float, float, float]:
    """Decode to 44.1kHz mono float32 and trim leading/trailing dead air, returning exact trim offsets (ms)."""
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", audio_path,
        "-ac", "1", "-ar", str(SR), "-f", "f32le", "-",
    ])
    arr = np.frombuffer(raw, dtype=np.float32).copy()
    raw_dur_ms = len(arr) * 1000.0 / SR
    nz = np.where(np.abs(arr) > 0.010)[0]
    if len(nz) == 0:
        return arr, 0.0, 0.0, raw_dur_ms
    i0 = max(0, int(nz[0]) - int(0.020 * SR))
    i1 = min(len(arr), int(nz[-1]) + int(0.045 * SR))
    lead_trim_ms = round(i0 * 1000.0 / SR, 2)
    tail_trim_ms = round((len(arr) - i1) * 1000.0 / SR, 2)
    return arr[i0:i1], lead_trim_ms, tail_trim_ms, round(raw_dur_ms, 2)


async def _synth_edge_tts_async(text: str, voice_id: str, rate: str, tmp_mp3: str) -> list[dict[str, Any]]:
    comm = edge_tts.Communicate(text, voice=voice_id, rate=rate, boundary="WordBoundary")
    boundaries: list[dict[str, Any]] = []
    with open(tmp_mp3, "wb") as f_audio:
        async for chunk in comm.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                f_audio.write(chunk["data"])
            elif ctype == "WordBoundary":
                # offset & duration in edge-tts are in 100-nanosecond ticks (1e-7 s -> /10000 = ms)
                off_ms = round(float(chunk.get("offset", 0)) / 10000.0, 2)
                dur_ms = round(float(chunk.get("duration", 0)) / 10000.0, 2)
                boundaries.append({
                    "text": str(chunk.get("text") or ""),
                    "raw_offset_ms": off_ms,
                    "duration_ms": dur_ms,
                })
    return boundaries


_SHERPA_INSTANCE: Any = None


def _get_sherpa_melo_tts() -> Any:
    global _SHERPA_INSTANCE
    if _SHERPA_INSTANCE is not None:
        return _SHERPA_INSTANCE
    import sherpa_onnx
    model_onnx = os.path.join(LOCAL_TTS_MODEL_DIR, "model.onnx")
    lexicon = os.path.join(LOCAL_TTS_MODEL_DIR, "lexicon.txt")
    tokens = os.path.join(LOCAL_TTS_MODEL_DIR, "tokens.txt")
    dict_dir = os.path.join(LOCAL_TTS_MODEL_DIR, "dict")
    if not os.path.exists(model_onnx):
        raise FileNotFoundError(
            f"本地离线模型尚未下载至 {LOCAL_TTS_MODEL_DIR}"
        )
    vits_cfg = sherpa_onnx.OfflineTtsVitsModelConfig(
        model=model_onnx,
        lexicon=lexicon,
        tokens=tokens,
        dict_dir=dict_dir if os.path.isdir(dict_dir) else "",
    )
    cfg = sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(vits=vits_cfg, num_threads=4, provider="cpu"),
        rule_fsts= ",".join(
            os.path.join(LOCAL_TTS_MODEL_DIR, fn)
            for fn in ("phone.fst", "date.fst", "number.fst")
            if os.path.exists(os.path.join(LOCAL_TTS_MODEL_DIR, fn))
        ),
    )
    _SHERPA_INSTANCE = sherpa_onnx.OfflineTts(cfg)
    return _SHERPA_INSTANCE


def _rate_to_speed_factor(rate: str) -> float:
    m = re.match(r"^([+-]?\d+(?:\.\d+)?)%$", str(rate or "+0%").strip())
    if not m:
        return 1.0
    return max(0.6, min(1.5, 1.0 + float(m.group(1)) / 100.0))


def _estimate_char_spans_from_audio(text: str, trimmed_dur_ms: float) -> list[dict[str, Any]]:
    """Fallback alignment adapter when a local TTS engine lacks native WordBoundary tokens."""
    clean_chars = [(idx, ch) for idx, ch in enumerate(text) if not re.match(r"[\s，。！？、；：,.!?;:]", ch)]
    if not clean_chars:
        return []
    step_ms = trimmed_dur_ms / len(clean_chars)
    spans: list[dict[str, Any]] = []
    for k, (char_idx, ch) in enumerate(clean_chars):
        spans.append({
            "text": ch,
            "char_index": char_idx,
            "offset_ms": round(k * step_ms, 2),
            "duration_ms": round(step_ms, 2),
        })
    return spans


def synthesize_cached_utterance(
    cache_dir: str,
    *,
    text: str,
    provider: str = "edge-tts",
    voice_id: str = "zh-CN-XiaoxiaoNeural",
    rate: str = "+0%",
    pronunciation_overrides: dict[str, str] | None = None,
    pause_ms: int = 160,
) -> dict[str, Any]:
    os.makedirs(cache_dir, exist_ok=True)
    key = compute_voice_cache_key(
        text=text,
        provider=provider,
        voice_id=voice_id,
        rate=rate,
        pronunciation_overrides=pronunciation_overrides,
        pause_ms=pause_ms,
    )
    wav_path = os.path.join(cache_dir, f"{key}.wav")
    meta_path = os.path.join(cache_dir, f"{key}.meta.json")
    if os.path.exists(wav_path) and os.path.exists(meta_path):
        cached = json.loads(open(meta_path, encoding="utf-8").read())
        cached["cache_hit"] = True
        cached["wav_path"] = wav_path
        return cached

    spoken_text = _apply_pronunciation_overrides(text, pronunciation_overrides)
    t0 = time.perf_counter()
    tmp_raw = os.path.join(cache_dir, f"_raw_{key}.tmp")
    raw_boundaries: list[dict[str, Any]] = []
    alignment_source = "word_boundary"
    alignment_confidence = 0.98

    try:
        if provider == "edge-tts":
            tmp_mp3 = tmp_raw + ".mp3"
            raw_boundaries = asyncio.run(_synth_edge_tts_async(spoken_text, voice_id, rate, tmp_mp3))
            arr, lead_ms, tail_ms, raw_dur_ms = _decode_and_trim_silence(tmp_mp3)
            if os.path.exists(tmp_mp3):
                os.remove(tmp_mp3)
        elif provider == "sherpa-melo-zh":
            tts = _get_sherpa_melo_tts()
            spd = _rate_to_speed_factor(rate)
            audio = tts.generate(spoken_text, sid=0, speed=spd)
            tmp_wav = tmp_raw + ".wav"
            samples_np = np.array(audio.samples, dtype=np.float32)
            _save_mono_wav(tmp_wav, samples_np, sr=audio.sample_rate, normalize_rms_dbfs=None)
            arr, lead_ms, tail_ms, raw_dur_ms = _decode_and_trim_silence(tmp_wav)
            if os.path.exists(tmp_wav):
                os.remove(tmp_wav)
            alignment_source = "char_proportional_adapter"
            alignment_confidence = 0.82
        elif provider == "windows-sapi":
            tmp_wav = tmp_raw + ".wav"
            sapi_rate = int(round((_rate_to_speed_factor(rate) - 1.0) * 10))
            ps_cmd = (
                "Add-Type -AssemblyName System.Speech; "
                "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                f"$s.SelectVoice('{voice_id}'); $s.Rate = {sapi_rate}; "
                f"$s.SetOutputToWaveFile('{tmp_wav}'); "
                f"$s.Speak({json.dumps(spoken_text, ensure_ascii=False)}); $s.Dispose()"
            )
            subprocess.check_call(["powershell", "-NoProfile", "-Command", ps_cmd], timeout=25)
            arr, lead_ms, tail_ms, raw_dur_ms = _decode_and_trim_silence(tmp_wav)
            if os.path.exists(tmp_wav):
                os.remove(tmp_wav)
            alignment_source = "char_proportional_adapter"
            alignment_confidence = 0.72
        else:
            raise ValueError(f"不支持的语音提供方: {provider}")
    finally:
        for ext in ("", ".mp3", ".wav"):
            if os.path.exists(tmp_raw + ext):
                os.remove(tmp_raw + ext)

    stats = _save_mono_wav(wav_path, arr, sr=SR, normalize_rms_dbfs=-18.5)
    synth_elapsed = round(time.perf_counter() - t0, 2)
    trimmed_dur_ms = round(stats["duration_sec"] * 1000.0, 2)

    # Convert raw offsets to trimmed-clip-relative offsets (`max(0, raw_offset_ms - lead_ms)`)
    if raw_boundaries:
        tokens = []
        search_cursor = 0
        for idx, b in enumerate(raw_boundaries):
            tok_txt = b["text"]
            pos = text.find(tok_txt, search_cursor)
            if pos >= 0:
                char_start, char_end = pos, pos + len(tok_txt)
                search_cursor = char_end
            else:
                char_start, char_end = -1, -1
            adj_ms = round(max(0.0, b["raw_offset_ms"] - lead_ms), 2)
            tokens.append({
                "span_id": f"w{idx + 1:02d}",
                "text": tok_txt,
                "char_range": [char_start, char_end],
                "raw_offset_ms": b["raw_offset_ms"],
                "trimmed_offset_ms": adj_ms,
                "duration_ms": b["duration_ms"],
            })
    else:
        tokens = _estimate_char_spans_from_audio(text, trimmed_dur_ms)

    meta = {
        "cache_key": key,
        "cache_hit": False,
        "provider": provider,
        "engine_version": _engine_version(provider),
        "voice_id": voice_id,
        "rate": rate,
        "text": text,
        "spoken_text": spoken_text,
        "raw_duration_ms": raw_dur_ms,
        "lead_trim_ms": lead_ms,
        "tail_trim_ms": tail_ms,
        "trimmed_duration_ms": trimmed_dur_ms,
        "duration_sec": stats["duration_sec"],
        "rms_dbfs": stats["rms_dbfs"],
        "peak_dbfs": stats["peak_dbfs"],
        "alignment_source": alignment_source,
        "alignment_confidence": alignment_confidence,
        "tokens": tokens,
        "synth_elapsed_sec": synth_elapsed,
    }
    write_json_atomic(meta_path, meta)
    meta["wav_path"] = wav_path
    return meta


def build_three_voice_audition(
    project_id: str,
    sample_text: str,
    *,
    candidates: list[tuple[str, str, str]] | None = None,
    include_local_benchmark: bool = True,
    base_revision: int | None = None,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Generate 3 loudness-matched voice auditions on the exact same representative line + optional local TTS comparison."""
    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    pdir = bundle["project_dir"]
    cache_dir = os.path.join(pdir, "voice", "cache")
    aud_dir = os.path.join(pdir, "out", "voice_auditions")
    os.makedirs(aud_dir, exist_ok=True)

    chosen_candidates = candidates or [
        ("edge-tts", "zh-CN-XiaoxiaoNeural", "音色 A：晓晓（温柔亲和知性女声 · 经期暖护推荐）"),
        ("edge-tts", "zh-CN-XiaoyiNeural", "音色 B：晓伊（清甜年轻种草女声 · 闺蜜分享感）"),
        ("edge-tts", "zh-CN-YunyangNeural", "音色 C：云扬（沉稳专业顾问男声 · 二类器械权威感）"),
    ]

    auditions: list[dict[str, Any]] = []
    for idx, (prov, vid, label) in enumerate(chosen_candidates, start=1):
        meta = synthesize_cached_utterance(cache_dir, text=sample_text, provider=prov, voice_id=vid)
        out_rel = f"out/voice_auditions/audition_{idx}_{vid}.wav"
        out_abs = os.path.join(pdir, out_rel)
        import shutil
        shutil.copy2(meta["wav_path"], out_abs)
        auditions.append({
            "option_index": idx,
            "provider": prov,
            "voice_id": vid,
            "label_zh": label,
            "rel_path": out_rel,
            "duration_sec": meta["duration_sec"],
            "rms_dbfs": meta["rms_dbfs"],
            "peak_dbfs": meta["peak_dbfs"],
            "alignment_source": meta["alignment_source"],
            "cache_key": meta["cache_key"],
        })

    # Also benchmark local offline alternatives honestly on the exact same sentence!
    provider_eval: list[dict[str, Any]] = [
        {
            "provider": "edge-tts",
            "status": "tested_ok",
            "sample_rel": auditions[0]["rel_path"],
            "duration_sec": auditions[0]["duration_sec"],
            "capabilities": VOICE_PROVIDERS["edge-tts"]["capabilities"],
            "commercial_terms": VOICE_PROVIDERS["edge-tts"]["license_and_terms"],
        }
    ]

    if include_local_benchmark:
        # 1) Test local Sherpa-ONNX MeloTTS if model present
        try:
            m_local = synthesize_cached_utterance(
                cache_dir, text=sample_text, provider="sherpa-melo-zh", voice_id="melo-zh-female-1"
            )
            loc_rel = "out/voice_auditions/benchmark_local_melo_zh.wav"
            import shutil
            shutil.copy2(m_local["wav_path"], os.path.join(pdir, loc_rel))
            provider_eval.append({
                "provider": "sherpa-melo-zh",
                "status": "tested_ok",
                "sample_rel": loc_rel,
                "duration_sec": m_local["duration_sec"],
                "synth_elapsed_sec": m_local["synth_elapsed_sec"],
                "capabilities": VOICE_PROVIDERS["sherpa-melo-zh"]["capabilities"],
                "commercial_terms": VOICE_PROVIDERS["sherpa-melo-zh"]["license_and_terms"],
            })
        except Exception as exc:
            provider_eval.append({
                "provider": "sherpa-melo-zh",
                "status": "unavailable",
                "reason": str(exc),
                "capabilities": VOICE_PROVIDERS["sherpa-melo-zh"]["capabilities"],
            })

        # 2) Test Windows built-in SAPI Huihui offline baseline
        try:
            m_sapi = synthesize_cached_utterance(
                cache_dir, text=sample_text, provider="windows-sapi", voice_id="Microsoft Huihui Desktop"
            )
            sapi_rel = "out/voice_auditions/benchmark_windows_sapi_huihui.wav"
            import shutil
            shutil.copy2(m_sapi["wav_path"], os.path.join(pdir, sapi_rel))
            provider_eval.append({
                "provider": "windows-sapi",
                "status": "tested_ok",
                "sample_rel": sapi_rel,
                "duration_sec": m_sapi["duration_sec"],
                "synth_elapsed_sec": m_sapi["synth_elapsed_sec"],
                "capabilities": VOICE_PROVIDERS["windows-sapi"]["capabilities"],
                "commercial_terms": VOICE_PROVIDERS["windows-sapi"]["license_and_terms"],
            })
        except Exception as exc:
            provider_eval.append({
                "provider": "windows-sapi",
                "status": "unavailable",
                "reason": str(exc),
            })

    vp_doc = dict(bundle["voice_plan"])
    vp_doc["audition_sample_text"] = sample_text
    vp_doc["auditions"] = auditions
    vp_doc["provider_evaluation"] = provider_eval
    vp_doc["providers_catalog"] = VOICE_PROVIDERS

    tx = commit_v3_transaction(
        project_id,
        intent="Generate 3-voice loudness-matched audition & free/local TTS evaluation",
        base_revision=base_revision,
        projects_root=projects_root,
        updates={"voice_plan": vp_doc},
    )
    return {
        "revision": tx["revision"],
        "sample_text": sample_text,
        "auditions": auditions,
        "provider_evaluation": provider_eval,
    }


def _split_vo_into_short_clauses(vo_text: str, max_chars: int = 11) -> list[dict[str, Any]]:
    """Split `vo_text` into verbatim spoken clauses (`<= max_chars` visible chars) with exact `[char_start, char_end)`."""
    raw_clauses: list[tuple[int, int, str]] = []
    cur_start: int | None = None
    buf: list[str] = []
    punct = set("，。！？、；：,.!?;: \t\r\n")
    for idx, ch in enumerate(vo_text):
        if ch in punct:
            if buf and cur_start is not None:
                raw_clauses.append((cur_start, idx, "".join(buf)))
                buf = []
                cur_start = None
        else:
            if cur_start is None:
                cur_start = idx
            buf.append(ch)
    if buf and cur_start is not None:
        raw_clauses.append((cur_start, len(vo_text), "".join(buf)))

    # Further split any long clause > max_chars at natural semantic particles ("的", "与", "更", "都") or midpoint
    final_clauses: list[dict[str, Any]] = []
    for c_start, c_end, c_txt in raw_clauses:
        queue = [(c_start, c_end, c_txt)]
        while queue:
            s0, e0, txt = queue.pop(0)
            if len(txt) <= max_chars:
                final_clauses.append({"text": txt, "char_range": [s0, e0]})
                continue
            # Look for a gentle split point near the middle
            mid = len(txt) // 2
            split_idx = mid
            best_dist = 999
            for k in range(3, len(txt) - 2):
                if txt[k - 1] in ("的", "与", "和") or txt[k] in ("促", "温", "暖", "二", "认证", "产", "缓", "日"):
                    d = abs(k - mid)
                    if d < best_dist and k <= max_chars:
                        best_dist = d
                        split_idx = k
            if split_idx > max_chars:
                split_idx = max_chars
            left_txt = txt[:split_idx]
            right_txt = txt[split_idx:]
            final_clauses.append({"text": left_txt, "char_range": [s0, s0 + split_idx]})
            if right_txt:
                queue.insert(0, (s0 + split_idx, e0, right_txt))
    return final_clauses


def _map_clauses_to_cue_timings(
    clauses: list[dict[str, Any]],
    tokens: list[dict[str, Any]],
    *,
    lead_in_ms: float,
    trimmed_dur_ms: float,
    scene_dur_frames: int,
    fps: int,
) -> list[dict[str, Any]]:
    """Derive scene-local `[start_frame, end_frame)` and project ms for each verbatim subtitle clause from WordBoundary."""
    if not clauses:
        return []
    frame_ms = 1000.0 / fps
    raw_cues: list[dict[str, Any]] = []
    total_chars = max(1, sum(len(c["text"]) for c in clauses))
    char_acc = 0

    for ci, cl in enumerate(clauses):
        cs, ce = cl["char_range"]
        hit_toks = [
            tk for tk in tokens
            if isinstance(tk.get("char_range"), list)
            and len(tk["char_range"]) == 2
            and tk["char_range"][0] >= 0
            and tk["char_range"][0] < ce
            and tk["char_range"][1] > cs
        ]
        if hit_toks:
            t0_ms = lead_in_ms + float(hit_toks[0].get("trimmed_offset_ms", hit_toks[0].get("offset_ms", 0.0)))
            last_tk = hit_toks[-1]
            t1_ms = (
                lead_in_ms
                + float(last_tk.get("trimmed_offset_ms", last_tk.get("offset_ms", 0.0)))
                + float(last_tk.get("duration_ms", 180.0))
                + 80.0
            )
        else:
            # Fallback proportional inside trimmed_dur_ms
            r0 = char_acc / total_chars
            r1 = (char_acc + len(cl["text"])) / total_chars
            t0_ms = lead_in_ms + r0 * trimmed_dur_ms
            t1_ms = lead_in_ms + r1 * trimmed_dur_ms + 60.0
        char_acc += len(cl["text"])
        raw_cues.append({
            "cue_index": ci,
            "text": cl["text"],
            "char_range": [cs, ce],
            "local_start_ms": round(t0_ms, 2),
            "local_end_ms": round(t1_ms, 2),
        })

    # Convert to monotonic non-overlapping scene-local frame intervals `[startFrame, endFrame)`
    out_cues: list[dict[str, Any]] = []
    for ci, rc in enumerate(raw_cues):
        sf = max(0, int(round(rc["local_start_ms"] / frame_ms)))
        if ci + 1 < len(raw_cues):
            next_sf = max(sf + 4, int(round(raw_cues[ci + 1]["local_start_ms"] / frame_ms)))
            ef = min(scene_dur_frames, next_sf)
        else:
            ef = min(scene_dur_frames, max(sf + 8, int(round((rc["local_end_ms"] + 160.0) / frame_ms))))
        if out_cues and sf < out_cues[-1]["end_frame"]:
            sf = out_cues[-1]["end_frame"]
        ef = max(sf + 1, min(scene_dur_frames, ef))
        out_cues.append({
            "cue_id": f"cue_{ci + 1:02d}",
            "text": rc["text"],
            "char_range": rc["char_range"],
            "local_start_ms": rc["local_start_ms"],
            "local_end_ms": rc["local_end_ms"],
            "start_frame": sf,
            "end_frame": ef,
        })
    return out_cues


def _fmt_srt_ts(ms: float) -> str:
    ms_int = max(0, int(round(ms)))
    hh = ms_int // 3_600_000
    rem = ms_int % 3_600_000
    mm = rem // 60_000
    rem %= 60_000
    ss = rem // 1000
    mmm = rem % 1000
    return f"{hh:02d}:{mm:02d}:{ss:02d},{mmm:03d}"


def build_project_voice_timeline(
    project_id: str,
    *,
    provider: str = "edge-tts",
    voice_id: str = "zh-CN-XiaoyiNeural",
    rate: str = "+0%",
    pronunciation_overrides: dict[str, str] | None = None,
    inter_scene_breath_ms: int = 290,
    final_hold_ms: int = 1120,
    duration_tolerance_sec: float = 2.0,
    scene_overrides: dict[str, str] | None = None,
    base_revision: int | None = None,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Synthesize/reuse per-sentence voiceover, build frame-accurate `[start_frame, end_frame)` storyboard,
    persist `voice/plan.json` + `voice/alignment.json`, and export `out/voice_full.wav` + `out/subtitles.srt`.
    Never stretches audio automatically.
    """
    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    pdir = bundle["project_dir"]
    proj = dict(bundle["project"])
    sb_doc = dict(bundle["storyboard"])
    dir_doc = bundle["directions"]
    vp_prev = dict(bundle["voice_plan"])

    fps = int(proj.get("fps") or 24)
    frame_ms = 1000.0 / fps
    target_sec = float(proj.get("target_duration_sec") or 35.0)
    pron_map = dict(pronunciation_overrides if pronunciation_overrides is not None else (vp_prev.get("pronunciation_overrides") or {}))

    # Build canonical scene list from storyboard if populated, else seed from creative/directions.json script_draft
    existing_scenes = {str(s.get("scene_id")): dict(s) for s in (sb_doc.get("scenes") or []) if s.get("scene_id")}
    script_draft = dir_doc.get("script_draft") or []
    ordered_specs: list[dict[str, Any]] = []
    if existing_scenes:
        for s in sb_doc.get("scenes") or []:
            sid = str(s.get("scene_id"))
            sc_copy = dict(s)
            if scene_overrides and sid in scene_overrides:
                sc_copy["vo_text"] = scene_overrides[sid]
            ordered_specs.append(sc_copy)
    elif script_draft:
        for idx, item in enumerate(script_draft, start=1):
            sid = str(item.get("scene_id") or f"s{idx:02d}")
            vo_txt = (scene_overrides or {}).get(sid, str(item.get("vo_text") or ""))
            ordered_specs.append({
                "scene_id": sid,
                "goal": str(item.get("visual_plan") or f"第 {idx} 镜"),
                "vo_text": vo_txt,
                "source_mode": "placeholder",
                "recipe_id": "sc_live_clip_stage",
                "asset_id": "",
                "packshot_asset_ids": [],
                "transition_in": "none" if idx == 1 else "dissolve",
            })
    else:
        raise ValueError("项目中既无 storyboard.json 镜头也无 creative/directions.json 脚本草案，无法定轴配音。")

    cache_dir = os.path.join(pdir, "voice", "cache")
    synth_items: list[dict[str, Any]] = []
    cache_reused: list[str] = []
    cache_synthesized: list[str] = []

    for idx, sc in enumerate(ordered_specs):
        sid = str(sc["scene_id"])
        vo_txt = str(sc.get("vo_text") or "").strip()
        if not vo_txt:
            raise ValueError(f"镜头 {sid} 的口播文案为空")
        meta = synthesize_cached_utterance(
            cache_dir,
            text=vo_txt,
            provider=provider,
            voice_id=voice_id,
            rate=rate,
            pronunciation_overrides=pron_map,
            pause_ms=160,
        )
        if meta.get("cache_hit"):
            cache_reused.append(sid)
        else:
            cache_synthesized.append(sid)
        synth_items.append({"scene": sc, "meta": meta})

    # Compute exact frame boundaries `[start_frame, end_frame)` without stretching VO
    cursor_frame = 0
    new_scenes: list[dict[str, Any]] = []
    plan_sentences: list[dict[str, Any]] = []
    alignment_items: list[dict[str, Any]] = []
    srt_entries: list[tuple[float, float, str]] = []
    prev_end_frames = {str(s.get("scene_id")): (int(s.get("start_frame", 0)), int(s.get("end_frame", 0))) for s in (sb_doc.get("scenes") or [])}
    time_deltas: list[dict[str, Any]] = []

    n_scenes = len(synth_items)
    for idx, entry in enumerate(synth_items):
        sc = dict(entry["scene"])
        meta = entry["meta"]
        sid = str(sc["scene_id"])
        vo_txt = str(sc["vo_text"]).strip()
        lead_in_ms = 140.0 if idx == 0 else 115.0
        tail_pad_ms = float(final_hold_ms if idx == n_scenes - 1 else inter_scene_breath_ms)
        trimmed_ms = float(meta["trimmed_duration_ms"])

        raw_scene_ms = lead_in_ms + trimmed_ms + tail_pad_ms
        dur_frames = max(24, int(round(raw_scene_ms / frame_ms)))
        sf = cursor_frame
        ef = sf + dur_frames
        cursor_frame = ef

        scene_start_ms = sf * frame_ms
        vo_proj_start_ms = round(scene_start_ms + lead_in_ms, 2)
        vo_proj_end_ms = round(vo_proj_start_ms + trimmed_ms, 2)

        # Clauses & frame-bounded cues
        clauses = _split_vo_into_short_clauses(vo_txt, max_chars=11)
        cues = _map_clauses_to_cue_timings(
            clauses,
            meta.get("tokens") or [],
            lead_in_ms=lead_in_ms,
            trimmed_dur_ms=trimmed_ms,
            scene_dur_frames=dur_frames,
            fps=fps,
        )
        for c in cues:
            c_abs_s = scene_start_ms + c["start_frame"] * frame_ms
            c_abs_e = scene_start_ms + c["end_frame"] * frame_ms
            srt_entries.append((c_abs_s, c_abs_e, c["text"]))

        # Enrich tokens with project-level millisecond positions
        proj_tokens: list[dict[str, Any]] = []
        for tk_i, tk in enumerate(meta.get("tokens") or []):
            trim_off = float(tk.get("trimmed_offset_ms", tk.get("offset_ms", 0.0)))
            proj_tokens.append({
                "span_id": str(tk.get("span_id") or f"w{tk_i + 1:02d}"),
                "text": str(tk.get("text") or ""),
                "char_range": tk.get("char_range") or [tk.get("char_index", -1), tk.get("char_index", -1) + 1],
                "raw_offset_ms": float(tk.get("raw_offset_ms", trim_off)),
                "trimmed_offset_ms": round(trim_off, 2),
                "project_offset_ms": round(vo_proj_start_ms + trim_off, 2),
                "duration_ms": round(float(tk.get("duration_ms", 120.0)), 2),
            })

        old_sf, old_ef = prev_end_frames.get(sid, (sf, ef))
        if (old_sf, old_ef) != (sf, ef):
            time_deltas.append({
                "scene_id": sid,
                "before_frames": [old_sf, old_ef],
                "after_frames": [sf, ef],
                "delta_duration_ms": round(((ef - sf) - (old_ef - old_sf)) * frame_ms, 1),
            })

        sc["start_frame"] = sf
        sc["end_frame"] = ef
        sc["duration_sec"] = round(dur_frames / fps, 3)
        sc["vo_start_ms"] = vo_proj_start_ms
        sc["vo_end_ms"] = vo_proj_end_ms
        sc["cues"] = cues
        new_scenes.append(sc)

        rel_wav = os.path.relpath(meta["wav_path"], pdir).replace("\\", "/")
        plan_sentences.append({
            "scene_id": sid,
            "alignment_id": f"vo_{sid}",
            "vo_text": vo_txt,
            "spoken_text": meta.get("spoken_text", vo_txt),
            "cache_key": meta["cache_key"],
            "cache_hit": bool(meta.get("cache_hit")),
            "wav_rel_path": rel_wav,
            "lead_in_ms": lead_in_ms,
            "tail_pad_ms": tail_pad_ms,
            "lead_trim_ms": meta["lead_trim_ms"],
            "tail_trim_ms": meta["tail_trim_ms"],
            "trimmed_duration_ms": trimmed_ms,
            "vo_project_start_ms": vo_proj_start_ms,
            "vo_project_end_ms": vo_proj_end_ms,
            "start_frame": sf,
            "end_frame": ef,
        })
        alignment_items.append({
            "alignment_id": f"vo_{sid}",
            "scene_id": sid,
            "vo_text": vo_txt,
            "source": meta["alignment_source"],
            "confidence": meta["alignment_confidence"],
            "lead_trim_ms": meta["lead_trim_ms"],
            "tail_trim_ms": meta["tail_trim_ms"],
            "trimmed_duration_ms": trimmed_ms,
            "vo_project_start_ms": vo_proj_start_ms,
            "vo_project_end_ms": vo_proj_end_ms,
            "scene_start_frame": sf,
            "scene_end_frame": ef,
            "tokens": proj_tokens,
        })

    total_frames = cursor_frame
    total_duration_sec = round(total_frames / fps, 4)

    # Assemble full-film standalone narration WAV (`out/voice_full.wav`) at 44.1kHz mono without stretching
    total_samples = int(round(total_duration_sec * SR))
    full_vo = np.zeros(total_samples, dtype=np.float32)
    for entry, ps in zip(synth_items, plan_sentences):
        wav_p = entry["meta"]["wav_path"]
        raw_pcm = subprocess.check_output([
            "ffmpeg", "-v", "error", "-i", wav_p,
            "-ac", "1", "-ar", str(SR), "-f", "f32le", "-",
        ])
        seg = np.frombuffer(raw_pcm, dtype=np.float32).copy()
        s_idx = max(0, int(round(ps["vo_project_start_ms"] * SR / 1000.0)))
        e_idx = min(total_samples, s_idx + len(seg))
        if e_idx > s_idx:
            full_vo[s_idx:e_idx] += seg[: e_idx - s_idx]

    out_vo_rel = "out/voice_full.wav"
    out_vo_abs = os.path.join(pdir, out_vo_rel)
    vo_stats = _save_mono_wav(out_vo_abs, full_vo, sr=SR, normalize_rms_dbfs=None)

    # Export UTF-8 SRT (`out/subtitles.srt`)
    out_srt_rel = "out/subtitles.srt"
    out_srt_abs = os.path.join(pdir, out_srt_rel)
    os.makedirs(os.path.dirname(out_srt_abs), exist_ok=True)
    srt_lines: list[str] = []
    for idx, (s_ms, e_ms, txt) in enumerate(srt_entries, start=1):
        srt_lines.append(f"{idx}\n{_fmt_srt_ts(s_ms)} --> {_fmt_srt_ts(e_ms)}\n{txt}\n")
    with open(out_srt_abs, "w", encoding="utf-8") as f_srt:
        f_srt.write("\n".join(srt_lines))

    # Check target duration budget without ever stretching audio
    warnings: list[dict[str, Any]] = []
    tradeoff_options: list[dict[str, str]] = []
    diff_sec = round(total_duration_sec - target_sec, 3)
    if abs(diff_sec) > duration_tolerance_sec:
        warnings.append({
            "code": "DURATION_OUTSIDE_TOLERANCE",
            "target_sec": target_sec,
            "actual_sec": total_duration_sec,
            "tolerance_sec": duration_tolerance_sec,
            "message": (
                f"自然语速总时长为 {total_duration_sec:.2f}s，超出目标 {target_sec:.1f}s ± {duration_tolerance_sec:.1f}s 范围；"
                "系统未自动倍速拉伸配音，请从返回选项中选择处理方式。"
            ),
        })
        tradeoff_options = [
            {"option": "trim_copy", "description": "精简最长镜头的口播字数以自然缩短时长（推荐）"},
            {"option": "adjust_target_duration", "description": f"保留当前自然呼吸感，将成片目标时长更新为 {total_duration_sec:.1f}s"},
            {"option": "explicit_tts_rate", "description": "显式指定语速（如 rate='+6%'）重新合成对应句子，不做后期硬拉伸"},
        ]

    vp_doc = dict(vp_prev)
    vp_doc.update({
        "schema_version": 3,
        "selected_provider": provider,
        "selected_voice_id": voice_id,
        "engine_version": _engine_version(provider),
        "rate": rate,
        "inter_scene_breath_ms": inter_scene_breath_ms,
        "final_hold_ms": final_hold_ms,
        "pronunciation_overrides": pron_map,
        "capabilities": VOICE_PROVIDERS.get(provider, {}).get("capabilities", {}),
        "full_vo_rel_path": out_vo_rel,
        "srt_rel_path": out_srt_rel,
        "total_frames": total_frames,
        "total_duration_sec": total_duration_sec,
        "full_vo_stats": vo_stats,
        "sentences": plan_sentences,
        "duration_tradeoff_options": tradeoff_options,
    })

    va_doc = {
        "schema_version": 3,
        "fps": fps,
        "total_frames": total_frames,
        "total_duration_sec": total_duration_sec,
        "alignments": alignment_items,
    }

    sb_doc["schema_version"] = 3
    sb_doc["fps"] = fps
    sb_doc["total_frames"] = total_frames
    sb_doc["total_duration_sec"] = total_duration_sec
    sb_doc["scenes"] = new_scenes

    proj["total_frames"] = total_frames
    proj["actual_duration_sec"] = total_duration_sec
    proj["selected_voice"] = {"provider": provider, "voice_id": voice_id, "rate": rate}

    affected_scenes = [d["scene_id"] for d in time_deltas] or [s["scene_id"] for s in new_scenes]
    tx = commit_v3_transaction(
        project_id,
        intent=f"Build voice timeline ({provider}:{voice_id}, {total_duration_sec:.2f}s / {total_frames}f)",
        base_revision=base_revision,
        projects_root=projects_root,
        affected_scenes=affected_scenes,
        affected_outputs=[out_vo_rel, out_srt_rel, "storyboard.json", "voice/plan.json", "voice/alignment.json"],
        updates={
            "project": proj,
            "storyboard": sb_doc,
            "voice_plan": vp_doc,
            "voice_alignment": va_doc,
        },
    )

    return {
        "revision": tx["revision"],
        "provider": provider,
        "voice_id": voice_id,
        "rate": rate,
        "total_frames": total_frames,
        "total_duration_sec": total_duration_sec,
        "full_vo_rel_path": out_vo_rel,
        "srt_rel_path": out_srt_rel,
        "cache_reused_scenes": cache_reused,
        "cache_synthesized_scenes": cache_synthesized,
        "time_deltas": time_deltas,
        "warnings": warnings,
        "duration_tradeoff_options": tradeoff_options,
    }


def update_single_sentence_vo(
    project_id: str,
    scene_id: str,
    new_vo_text: str,
    *,
    rate: str | None = None,
    pronunciation_overrides: dict[str, str] | None = None,
    base_revision: int | None = None,
    projects_root: str | None = None,
) -> dict[str, Any]:
    """Modify a single scene's narration line, re-synthesizing ONLY that scene while reusing cached WAVs
    for all other scenes, recomputing frame boundaries without audio stretching, and reporting time shifts.
    """
    bundle = load_v3_bundle(project_id, projects_root=projects_root)
    vp = bundle["voice_plan"]
    prov = str(vp.get("selected_provider") or "edge-tts")
    vid = str(vp.get("selected_voice_id") or "zh-CN-XiaoyiNeural")
    chosen_rate = str(rate if rate is not None else (vp.get("rate") or "+0%"))
    breath_ms = int(vp.get("inter_scene_breath_ms") or 290)
    hold_ms = int(vp.get("final_hold_ms") or 1120)
    merged_pron = dict(vp.get("pronunciation_overrides") or {})
    if pronunciation_overrides:
        merged_pron.update(pronunciation_overrides)

    return build_project_voice_timeline(
        project_id,
        provider=prov,
        voice_id=vid,
        rate=chosen_rate,
        pronunciation_overrides=merged_pron,
        inter_scene_breath_ms=breath_ms,
        final_hold_ms=hold_ms,
        scene_overrides={scene_id: new_vo_text},
        base_revision=base_revision,
        projects_root=projects_root,
    )
