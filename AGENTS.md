# AGENTS.md — AI Agent & Human-in-the-Loop Collaboration Guide (v3.0)

`ecom-tvc-studio` v3 is a **Creative, Audio & Editable Jianying Delivery Studio** operated jointly by a **Chat AI Agent** (Antigravity / Codex / Claude Code / Cursor) via deterministic JSON CLI commands (`cli.py`) and a **Human Creator** via the lightweight Web Review Studio (`http://127.0.0.1:18765`).

> **Core Architecture Boundary**: Creative direction authoring, shot diagnosis, and review interpretation live in the Chat Agent; `cli.py` and `renderer_remotion` provide deterministic validation, rendering, alignment, audio mixing, and NLE export without embedding paid LLM/video-generation APIs inside the local server.

---

## 10-Step v3 Production Pipeline & Review Gates

| Step | Owner | Command / Action | Output |
| :--- | :--- | :--- | :--- |
| **1. Environment & Facts** | Agent + Human | `python cli.py doctor` → `python cli.py project init-v3` → `python cli.py assets import` | Hardware/dependency check, SHA-256 asset manifest, cutout derivatives, candidate vs confirmed facts (`facts.json`) |
| **2. 3 Visual Directions** | Agent → CLI | `python cli.py directions render --project <id> --spec-file <spec.json> ...` | 3 distinct visual directions × 3 real `1080×1920` keyframes (`9` PNGs + `3×3` board) on the exact same script |
| **3. Direction & Copy Lock** | Human → Agent | `python cli.py directions select --project <id> --direction <dir_id>` | Locked `selected_direction_id` & confirmed narration copy (switching directions never mutates script) |
| **4. 3-Voice Audition & Full VO** | Agent + Human | `python cli.py voice audition` → user picks voice → `python cli.py voice build` | 3 loudness-matched voice auditions + local TTS benchmark; full `+0%` natural VO (`out/voice_full.wav`), `WordBoundary` alignment (`voice/alignment.json`) & UTF-8 SRT |
| **5. Unified Events & Placeholder Sample** | Agent → CLI | `python cli.py events compile` → `python cli.py preview --project <id> --mode placeholder` | Unified event table (`events.json`) + clearly labeled placeholder rhythm sample (`out/preview_placeholder.mp4`) |
| **6. Jimeng Shot Cards** | Agent → Human | `python cli.py shots cards --project <id>` | Per-scene anti-distortion two-stage shot cards (`out/shot_cards.md`) using only confirmed facts & scale reference photos |
| **7. Returned Clip Diagnosis** | Human → Agent | `python cli.py assets import --project <id> --path <clips_dir>` | Probe, contact strips, scale/motion/typo diagnosis (`reviews/asset_diagnosis.json`), trim/crop rescue or optional user-controlled regeneration |
| **8. Sound Design & G2 Complete Sample** | Agent + Human | `python cli.py sound plan` → `sound render` → `preview --mode lowres` → `review collect` | **Gate G2**: 48kHz stem mix (BGM speech ducking + two-offset synced SFX, `-1.0 dBFS` ceiling), ~35s complete sample (`out/g2_complete_lowres.mp4`), 9-scene & cut-boundary QA sheets, live Web Studio review |
| **9. Targeted Incremental Revisions** | Agent → CLI | `voice update-line` / `sound revise` / `project undo` | Optimistic `base_revision` lock, transactional snapshots, partial sentence/segment/audio-only rebuilds & 1-step undo |
| **10. G3 HD & Jianying Pro Delivery** | Agent → Human | `render --mode hd` → `render --mode plate` → `export jianying --install` → `export deliverables` | **Gate G3**: `1080×1920` HD MP4, UTF-8 SRT, standalone WAV, and self-contained multi-track **Jianying Pro** editable draft |

---

## Non-Negotiable Rules for AI Agents

1. **Fact & Packaging Integrity**:
   - Never apply AI image generation directly over official regulatory text, registration numbers, or brand logos — import official packshots untouched (`assets/official/`) and use alpha-trimmed cutouts (`assets/derived/`).
   - Never borrow claims, registration numbers, or physical dimensions from legacy demo projects (`sanjin-antang`, `examples/`).
2. **Honest Capability Boundaries**:
   - Programmatic checks verify frame counts, luma candidates, AV sync impulse residuals (`≤ 1` frame), peak ceiling, and VO-to-BGM SNR margin, **not** human subjective listening or real-time motion naturalness. Always distinguish machine-verified metrics from items awaiting human ear/eye review.
   - Expose only real TTS provider capabilities (`supports_emotion_knob: false` when unsupported); never stretch audio with `atempo` silently when narration exceeds target duration — surface explicit tradeoff options instead.
3. **Always Inspect Both QA Sheets Before Presenting Video**:
   - Run `python cli.py review collect --project <id>` and inspect both `out/preview_9x16.jpg` and `out/preview_transitions_9x16.jpg` for text clipping, ghosting, or cut-boundary flashes before asking the human to review.
4. **Safe Jianying Pro Installation**:
   - Always export a clean subtitle-free visual plate (`--mode plate`) before `export jianying` to prevent double subtitles.
   - Check that Jianying Pro is closed before `--install`, back up `root_meta_info.json`, and always install under a **new unique draft name** so existing user drafts are never overwritten.
5. **Git Hygiene**:
   - Keep local product photos, generated clips, voice caches, `.vendor/` upstreams, local TTS weights, and user machine paths out of public commits.
