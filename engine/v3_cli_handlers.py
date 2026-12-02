"""Modular CLI Subparser & Handler Registration for v3 Command Families (Section 8).

Implements:
  - `doctor`
  - `assets inspect|import`
  - `project init-v3|validate|migrate|undo`
  - `directions validate|render|select`
  - `voice audition|build|align|update-line`
  - `events compile|calibrate`
  - `sound plan|render|revise`
  - `shots cards`
  - `preview` / `render` (when target project is schema_version == 3)
  - `review collect`
All commands return the standardized v3 JSON envelope (`ok`, `project_id`, `revision`, `artifacts`, `changes`, `warnings`, `requires_input`).
"""

from __future__ import annotations

import json
import os
from typing import Any

from engine.asset_manager import import_assets_to_project, inspect_media_path
from engine.cli_envelope import emit_and_exit, make_envelope, make_error_envelope
from engine.creative_studio import (
    render_three_directions_keyframes,
    select_direction,
    validate_directions_spec,
)
from engine.doctor import run_doctor
from engine.deliverables_packager import export_final_deliverables
from engine.jianying_exporter import export_project_to_jianying
from engine.event_compiler import (
    build_and_verify_sync_calibration_clip,
    compile_project_events,
)
from engine.migrator import migrate_legacy_project
from engine.project_store import (
    ProjectValidationError,
    RevisionConflictError,
    get_project_dir,
    init_v3_project,
    is_v3_project,
    load_v3_bundle,
    undo_v3_project,
)
from engine.qa_collector import collect_project_review_qa
from engine.shot_card_studio import build_project_shot_cards_and_diagnosis
from engine.sound_designer import (
    apply_sound_revision,
    build_project_sound_plan,
    render_project_sound_mix,
)
from engine.timeline_compiler import render_project_video
from engine.validator import validate_v3_project
from engine.voice_studio import (
    build_project_voice_timeline,
    build_three_voice_audition,
    update_single_sentence_vo,
)


def register_v3_subparsers(sub: Any) -> None:
    # 1. doctor
    sub.add_parser("doctor", help="[v3] Check hardware, dependencies, browser, renderer, TTS & Jianying status")

    # 2. assets inspect/import
    p_ast = sub.add_parser("assets", help="[v3] Inspect or import media assets with SHA-256 & cutout derivation")
    ast_sub = p_ast.add_subparsers(dest="assets_cmd", required=True)

    p_ai = ast_sub.add_parser("inspect", help="Read-only inspection of a file or directory")
    p_ai.add_argument("--path", required=True)

    p_am = ast_sub.add_parser("import", help="Import files/directories into a v3 project")
    p_am.add_argument("--project", required=True)
    p_am.add_argument("--path", required=True, nargs="+")
    p_am.add_argument("--role", default="imported")
    p_am.add_argument("--no-strips", action="store_true")
    p_am.add_argument("--base-revision", type=int, default=None)

    # 3. project init-v3/validate/migrate/undo
    p_prj = sub.add_parser("project", help="[v3] Schema v3 project init, validation, legacy migration, and undo")
    prj_sub = p_prj.add_subparsers(dest="project_cmd", required=True)

    p_pi = prj_sub.add_parser("init-v3", help="Initialize a v3 project")
    p_pi.add_argument("--id", required=True)
    p_pi.add_argument("--name", required=True)
    p_pi.add_argument("--category", default="medical_device")
    p_pi.add_argument("--fps", type=int, default=24)
    p_pi.add_argument("--duration", type=float, default=35.0)
    p_pi.add_argument("--overwrite", action="store_true")

    p_pv = prj_sub.add_parser("validate", help="Validate v3 project timeline & asset references")
    p_pv.add_argument("--project", required=True)

    p_pm = prj_sub.add_parser("migrate", help="Migrate legacy v1/v2 project into a new v3 copy")
    p_pm.add_argument("--project", required=True)
    p_pm.add_argument("--target", default="")
    p_pm.add_argument("--dry-run", action="store_true")
    p_pm.add_argument("--overwrite", action="store_true")

    p_pu = prj_sub.add_parser("undo", help="Undo last project transaction and restore prior revision")
    p_pu.add_argument("--project", required=True)
    p_pu.add_argument("--base-revision", type=int, default=None)

    # 4. directions validate/render/select
    p_dir = sub.add_parser("directions", help="[v3] Validate, render, or select 3 visual directions on a shared script")
    dir_sub = p_dir.add_subparsers(dest="directions_cmd", required=True)

    p_dv = dir_sub.add_parser("validate", help="Validate Agent-authored creative directions JSON")
    p_dv.add_argument("--spec-file", required=True)

    p_dr = dir_sub.add_parser("render", help="Render 9 real 1080x1920 keyframes (3 directions x 3 slots)")
    p_dr.add_argument("--project", required=True)
    p_dr.add_argument("--spec-file", required=True)
    p_dr.add_argument("--box-3q", required=True)
    p_dr.add_argument("--box-front", required=True)
    p_dr.add_argument("--pouch", required=True)
    p_dr.add_argument("--base-revision", type=int, default=None)

    p_ds = dir_sub.add_parser("select", help="Lock chosen visual direction without modifying script")
    p_ds.add_argument("--project", required=True)
    p_ds.add_argument("--direction", required=True)
    p_ds.add_argument("--base-revision", type=int, default=None)

    # 5. voice audition/build/align/update-line
    p_vo3 = sub.add_parser("voice", help="[v3] Free/local TTS evaluation, 3-voice audition, full build & partial line update")
    vo_sub = p_vo3.add_subparsers(dest="voice_cmd", required=True)

    p_va = vo_sub.add_parser("audition", help="Synthesize 3 loudness-matched voice auditions + local TTS benchmark")
    p_va.add_argument("--project", required=True)
    p_va.add_argument("--text-file", default="")
    p_va.add_argument("--text", default="")
    p_va.add_argument("--base-revision", type=int, default=None)

    for sub_name in ("build", "align"):
        p_vb = vo_sub.add_parser(sub_name, help="Synthesize/reuse per-sentence VO, align WordBoundary & set frame intervals")
        p_vb.add_argument("--project", required=True)
        p_vb.add_argument("--provider", default="edge-tts")
        p_vb.add_argument("--voice-id", default="zh-CN-XiaoyiNeural")
        p_vb.add_argument("--rate", default="+0%")
        p_vb.add_argument("--breath-ms", type=int, default=290)
        p_vb.add_argument("--hold-ms", type=int, default=1120)
        p_vb.add_argument("--base-revision", type=int, default=None)

    p_vu = vo_sub.add_parser("update-line", help="Partially rebuild a single scene's VO without stretching other scenes")
    p_vu.add_argument("--project", required=True)
    p_vu.add_argument("--scene", required=True)
    p_vu.add_argument("--text-file", default="")
    p_vu.add_argument("--text", default="")
    p_vu.add_argument("--rate", default=None)
    p_vu.add_argument("--base-revision", type=int, default=None)

    # 6. events compile/calibrate
    p_ev = sub.add_parser("events", help="[v3] Compile unified visual/subtitle/sound events and verify AV sync")
    ev_sub = p_ev.add_subparsers(dest="events_cmd", required=True)

    p_ec = ev_sub.add_parser("compile", help="Compile events.json from storyboard & voice alignment")
    p_ec.add_argument("--project", required=True)
    p_ec.add_argument("--events-file", default="")
    p_ec.add_argument("--regenerate-defaults", action="store_true")
    p_ec.add_argument("--base-revision", type=int, default=None)

    p_ecal = ev_sub.add_parser("calibrate", help="Render & decode controlled AV sync calibration MP4 (<=1 frame check)")
    p_ecal.add_argument("--project", required=True)

    # 7. sound plan/render/revise
    p_snd = sub.add_parser("sound", help="[v3] ShotCraft-guided sound plan, provenance verification & 48kHz stem mix")
    snd_sub = p_snd.add_subparsers(dest="sound_cmd", required=True)

    p_sp = snd_sub.add_parser("plan", help="Build sound/plan.json with BGM ducking & synced SFX cues")
    p_sp.add_argument("--project", required=True)
    p_sp.add_argument("--bgm-gain-db", type=float, default=-7.5)
    p_sp.add_argument("--duck-db", type=float, default=-9.5)
    p_sp.add_argument("--sfx-offset-db", type=float, default=0.0)
    p_sp.add_argument("--base-revision", type=int, default=None)

    p_sr = snd_sub.add_parser("render", help="Render out/audio_mix.wav & out/audio_mix_nobgm.wav from local verified WAVs")
    p_sr.add_argument("--project", required=True)

    p_srev = snd_sub.add_parser("revise", help="Apply structured sound-only revision without re-rendering video")
    p_srev.add_argument("--project", required=True)
    p_srev.add_argument("--bgm-delta-db", type=float, default=0.0)
    p_srev.add_argument("--sfx-delta-db", type=float, default=0.0)
    p_srev.add_argument("--mute-events", nargs="*", default=[])
    p_srev.add_argument("--mute-scenes", nargs="*", default=[])
    p_srev.add_argument("--base-revision", type=int, default=None)

    # 8. shots cards
    p_sh = sub.add_parser("shots", help="[v3] Per-scene Jimeng two-stage shot cards & clip diagnosis")
    sh_sub = p_sh.add_subparsers(dest="shots_cmd", required=True)

    p_sc = sh_sub.add_parser("cards", help="Generate out/shot_cards.json & out/shot_cards.md")
    p_sc.add_argument("--project", required=True)
    p_sc.add_argument("--scenes", nargs="*", default=None)
    p_sc.add_argument("--base-revision", type=int, default=None)

    # 9. review collect
    p_rv = sub.add_parser("review", help="[v3] Automated QA collector (continuity, seek bounds, black candidates, contact sheets)")
    rv_sub = p_rv.add_subparsers(dest="review_cmd", required=True)

    p_rc = rv_sub.add_parser("collect", help="Collect QA frames, transition boundary sheet & machine diagnostics")
    p_rc.add_argument("--project", required=True)
    p_rc.add_argument("--video", default="out/g2_complete_lowres.mp4")

    # 10. export deliverables/jianying
    p_ex = sub.add_parser("export", help="[v3] Export final HD deliverables bundle or editable Windows Jianying Pro draft")
    ex_sub = p_ex.add_subparsers(dest="export_cmd", required=True)

    p_ed = ex_sub.add_parser("deliverables", help="Package & cross-verify 1080x1920 MP4, UTF-8 SRT, standalone WAV & manifest")
    p_ed.add_argument("--project", required=True)

    p_ej = ex_sub.add_parser("jianying", help="Build portable multi-track Jianying Pro draft and optionally install as unique draft")
    p_ej.add_argument("--project", required=True)
    p_ej.add_argument("--draft-name", default="")
    p_ej.add_argument("--max-scenes", type=int, default=None, help="Optional N-shot smoke test subset (e.g. 2)")
    p_ej.add_argument("--install", action="store_true", help="Install as a new unique draft into local Windows Jianying Pro")
    p_ej.add_argument("--draft-root", default="", help="Optional explicit Jianying draft root override")


def handle_v3_command(args: Any) -> bool:
    """Handle v3 commands if matched; return False to fall through to legacy v2 commands."""
    v3_only_cmds = ("doctor", "assets", "project", "directions", "voice", "events", "sound", "shots", "review", "export")
    if args.cmd in ("preview", "render"):
        try:
            pdir = get_project_dir(args.project)
            if not is_v3_project(pdir):
                return False
        except Exception:
            return False
    elif args.cmd not in v3_only_cmds:
        return False

    try:
        if args.cmd == "doctor":
            rep = run_doctor()
            emit_and_exit(make_envelope(ok=rep["ok"], warnings=rep.get("warnings") or [], doctor=rep))
            return True

        if args.cmd == "assets":
            if args.assets_cmd == "inspect":
                rep = inspect_media_path(args.path)
                warns = [w for it in rep["items"] for w in it.get("warnings", [])]
                emit_and_exit(make_envelope(ok=True, warnings=warns, **rep))
                return True

            if args.assets_cmd == "import":
                rep = import_assets_to_project(
                    args.project,
                    args.path,
                    role=args.role,
                    build_video_strips=not args.no_strips,
                    base_revision=args.base_revision,
                )
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rep["revision"],
                        artifacts=[a["rel_path"] for a in rep["imported_assets"]],
                        changes=[f"Imported {rep['imported_count']} asset(s) as '{args.role}'"],
                        warnings=[w for d in rep["video_diagnostics"] for w in d.get("warnings", [])],
                        video_diagnostics=rep["video_diagnostics"],
                        imported_assets=rep["imported_assets"],
                    )
                )
                return True

        if args.cmd == "project":
            if args.project_cmd == "init-v3":
                rep = init_v3_project(
                    project_id=args.id,
                    project_name=args.name,
                    category=args.category,
                    fps=args.fps,
                    target_duration_sec=args.duration,
                    overwrite=args.overwrite,
                )
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=rep["project"]["project_id"],
                        revision=rep["project"]["revision"],
                        artifacts=[os.path.join(rep["project_dir"], "project.json")],
                        changes=[f"Initialized schema v3 project '{args.name}'"],
                    )
                )
                return True

            if args.project_cmd == "validate":
                pdir = get_project_dir(args.project)
                rep = validate_v3_project(pdir)
                if not rep["ok"]:
                    emit_and_exit(
                        make_error_envelope(
                            error_code="PROJECT_VALIDATION_FAILED",
                            reason="项目配置或时间轴校验失败",
                            project_id=args.project,
                            revision=rep.get("revision"),
                            warnings=rep.get("warnings"),
                            errors=rep.get("errors"),
                        )
                    )
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rep.get("revision"),
                        warnings=rep.get("warnings"),
                        validation=rep,
                    )
                )
                return True

            if args.project_cmd == "migrate":
                rep = migrate_legacy_project(
                    args.project,
                    target_project_id=args.target or None,
                    dry_run=args.dry_run,
                    overwrite_target=args.overwrite,
                )
                extra = {k: v for k, v in rep.items() if k not in ("ok", "revision")}
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=rep["mapping"]["target_project_id"],
                        revision=rep.get("revision"),
                        changes=[f"Migrated '{args.project}' ({'dry-run' if args.dry_run else 'copy'})"],
                        **extra,
                    )
                )
                return True

            if args.project_cmd == "undo":
                rep = undo_v3_project(args.project, base_revision=args.base_revision)
                extra = {k: v for k, v in rep.items() if k not in ("project_id", "revision")}
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rep["revision"],
                        changes=[f"Restored revision {rep['restored_state_revision']} state"],
                        **extra,
                    )
                )
                return True

        if args.cmd == "directions":
            if args.directions_cmd == "validate":
                spec = json.loads(open(args.spec_file, encoding="utf-8").read())
                rep = validate_directions_spec(spec)
                emit_and_exit(make_envelope(ok=rep["ok"], warnings=rep["warnings"], errors=rep["errors"]))
                return True

            if args.directions_cmd == "render":
                spec = json.loads(open(args.spec_file, encoding="utf-8").read())
                rep = render_three_directions_keyframes(
                    args.project,
                    spec,
                    box_3q_asset_id=args.box_3q,
                    box_front_asset_id=args.box_front,
                    pouch_asset_id=args.pouch,
                    base_revision=args.base_revision,
                )
                artifacts = [rep["overview_board"]] + [
                    kf["rel_path"] for d in rep["directions"] for kf in d["keyframes"]
                ]
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rep["revision"],
                        artifacts=artifacts,
                        changes=[f"Rendered {rep['keyframe_count']} keyframes across 3 visual directions"],
                        requires_input=["select_direction", "confirm_script"],
                        overview_board=rep["overview_board"],
                    )
                )
                return True

            if args.directions_cmd == "select":
                rep = select_direction(args.project, args.direction, base_revision=args.base_revision)
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rep["revision"],
                        changes=[f"Locked visual direction '{args.direction}'"],
                    )
                )
                return True

        if args.cmd == "voice":
            if args.voice_cmd == "audition":
                txt = (
                    open(args.text_file, encoding="utf-8").read().strip()
                    if args.text_file
                    else str(args.text).strip()
                )
                if not txt:
                    raise ValueError("必须提供 --text-file 或 --text")
                rep = build_three_voice_audition(args.project, txt, base_revision=args.base_revision)
                extra = {k: v for k, v in rep.items() if k != "revision"}
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rep["revision"],
                        artifacts=[a["rel_path"] for a in rep["auditions"]],
                        changes=["Generated 3 loudness-matched voice auditions + local TTS benchmark"],
                        requires_input=["select_voice"],
                        **extra,
                    )
                )
                return True

            if args.voice_cmd in ("build", "align"):
                rep = build_project_voice_timeline(
                    args.project,
                    provider=args.provider,
                    voice_id=args.voice_id,
                    rate=args.rate,
                    inter_scene_breath_ms=args.breath_ms,
                    final_hold_ms=args.hold_ms,
                    base_revision=args.base_revision,
                )
                extra = {k: v for k, v in rep.items() if k not in ("revision", "warnings")}
                req_in = ["choose_duration_tradeoff"] if rep.get("duration_tradeoff_options") else []
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rep["revision"],
                        artifacts=[rep["full_vo_rel_path"], rep["srt_rel_path"]],
                        changes=[f"Built voice timeline ({rep['total_duration_sec']}s / {rep['total_frames']}f)"],
                        warnings=rep.get("warnings") or [],
                        requires_input=req_in,
                        **extra,
                    )
                )
                return True

            if args.voice_cmd == "update-line":
                txt = (
                    open(args.text_file, encoding="utf-8").read().strip()
                    if args.text_file
                    else str(args.text).strip()
                )
                if not txt:
                    raise ValueError("必须提供 --text-file 或 --text")
                rep = update_single_sentence_vo(
                    args.project,
                    args.scene,
                    txt,
                    rate=args.rate,
                    base_revision=args.base_revision,
                )
                extra = {k: v for k, v in rep.items() if k not in ("revision", "warnings")}
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rep["revision"],
                        artifacts=[rep["full_vo_rel_path"], rep["srt_rel_path"]],
                        changes=[f"Updated voice line for {args.scene} (reused {len(rep['cache_reused_scenes'])} cached lines)"],
                        warnings=rep.get("warnings") or [],
                        **extra,
                    )
                )
                return True

        if args.cmd == "events":
            if args.events_cmd == "compile":
                custom = json.loads(open(args.events_file, encoding="utf-8").read()) if args.events_file else None
                rep = compile_project_events(
                    args.project,
                    custom_events=custom,
                    regenerate_defaults=args.regenerate_defaults,
                    base_revision=args.base_revision,
                )
                extra = {k: v for k, v in rep.items() if k not in ("revision", "warnings")}
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rep["revision"],
                        artifacts=["events.json", "storyboard.json"],
                        changes=[f"Compiled {rep['resolved_count']}/{rep['event_count']} events"],
                        warnings=rep.get("warnings") or [],
                        **extra,
                    )
                )
                return True

            if args.events_cmd == "calibrate":
                pdir = get_project_dir(args.project)
                rep = build_and_verify_sync_calibration_clip(os.path.join(pdir, "out", "calibration"))
                emit_and_exit(
                    make_envelope(
                        ok=rep["ok"],
                        project_id=args.project,
                        artifacts=["out/calibration/sync_calibration_verified.mp4", "out/calibration/sync_calibration_report.json"],
                        changes=[f"Verified AV sync residual = {rep['residual_sync_error_frames']} frames"],
                        calibration=rep,
                    )
                )
                return True

        if args.cmd == "sound":
            if args.sound_cmd == "plan":
                rep = build_project_sound_plan(
                    args.project,
                    bgm_base_gain_db=args.bgm_gain_db,
                    bgm_duck_under_vo_db=args.duck_db,
                    sfx_master_offset_db=args.sfx_offset_db,
                    base_revision=args.base_revision,
                )
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rep["revision"],
                        artifacts=["sound/plan.json", rep["bgm_rel_path"]],
                        changes=[f"Planned BGM + {rep['cue_count']} synced SFX cues"],
                        warnings=rep.get("warnings") or [],
                    )
                )
                return True

            if args.sound_cmd == "render":
                b = load_v3_bundle(args.project)
                rep = render_project_sound_mix(args.project)
                emit_and_exit(
                    make_envelope(
                        ok=rep["ok"],
                        project_id=args.project,
                        revision=b["project"]["revision"],
                        artifacts=["out/audio_mix.wav", "out/audio_mix_nobgm.wav", "out/sound_mix_report.json"],
                        changes=["Rendered 48kHz stereo master audio mix & SFX stems"],
                        mix_report=rep,
                    )
                )
                return True

            if args.sound_cmd == "revise":
                rep = apply_sound_revision(
                    args.project,
                    bgm_gain_delta_db=args.bgm_delta_db,
                    sfx_gain_delta_db=args.sfx_delta_db,
                    mute_event_ids=args.mute_events,
                    mute_scenes=args.mute_scenes,
                    base_revision=args.base_revision,
                )
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rep["revision"],
                        artifacts=["sound/plan.json", "out/audio_mix.wav"],
                        changes=["Applied sound-only revision (zero video re-render)"],
                        **{k: v for k, v in rep.items() if k != "revision"},
                    )
                )
                return True

        if args.cmd == "shots":
            if args.shots_cmd == "cards":
                rep = build_project_shot_cards_and_diagnosis(
                    args.project,
                    only_scene_ids=args.scenes,
                    base_revision=args.base_revision,
                )
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rep["revision"],
                        artifacts=[rep["shot_cards_json"], rep["shot_cards_md"]],
                        changes=[f"Generated {rep['card_count']} Jimeng two-stage shot card(s)"],
                    )
                )
                return True

        if args.cmd in ("preview", "render"):
            mode = getattr(args, "mode", "lowres" if args.cmd == "preview" else "hd")
            rep = render_project_video(
                args.project,
                mode=mode,
                force_full_rerender=bool(getattr(args, "full", False)),
            )
            extra = {k: v for k, v in rep.items() if k != "revision"}
            emit_and_exit(
                make_envelope(
                    ok=True,
                    project_id=args.project,
                    revision=rep["revision"],
                    artifacts=[rep["output_rel_path"]],
                    changes=[
                        f"Rendered {mode} video ({len(rep['rendered_scenes'])} rendered, {len(rep['cache_hit_scenes'])} cached) in {rep['total_elapsed_sec']}s"
                    ],
                    **extra,
                )
            )
            return True

        if args.cmd == "review":
            if args.review_cmd == "collect":
                rep = collect_project_review_qa(args.project, video_rel_path=args.video)
                if not rep.get("ok"):
                    emit_and_exit(
                        make_error_envelope(
                            error_code="REVIEW_QA_FAILED",
                            reason="成片自动化质检发现错误",
                            project_id=args.project,
                            revision=rep.get("revision"),
                            errors=rep.get("errors"),
                            warnings=rep.get("warnings"),
                        )
                    )
                extra = {k: v for k, v in rep.items() if k not in ("ok", "project_id", "revision", "warnings")}
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rep.get("revision"),
                        artifacts=[rep["scene_overview_sheet"], rep["transition_boundary_sheet"], "reviews/qa_report.json"],
                        changes=["Collected 9-scene overview, cut-boundary transition sheet & luma diagnostics"],
                        warnings=rep.get("warnings") or [],
                        **extra,
                    )
                )
                return True

        if args.cmd == "export":
            b = load_v3_bundle(args.project)
            rev = b["project"].get("revision")
            if args.export_cmd == "deliverables":
                rep = export_final_deliverables(args.project)
                if not rep.get("ok"):
                    emit_and_exit(
                        make_error_envelope(
                            error_code="DELIVERABLES_INCONSISTENT",
                            reason="正式交付物一致性核验未通过",
                            project_id=args.project,
                            revision=rev,
                            errors=rep.get("consistency_errors"),
                        )
                    )
                emit_and_exit(
                    make_envelope(
                        ok=True,
                        project_id=args.project,
                        revision=rev,
                        artifacts=[
                            rep["deliverables"]["hd_mp4"]["rel_path"],
                            rep["deliverables"]["utf8_srt"]["rel_path"],
                            rep["deliverables"]["standalone_vo_wav"]["rel_path"],
                            "out/deliverables/DELIVERY_MANIFEST.json",
                        ],
                        changes=["Packaged and verified 1080x1920 HD MP4, UTF-8 SRT, standalone WAV & manifest"],
                        manifest=rep,
                    )
                )
                return True

            if args.export_cmd == "jianying":
                rep = export_project_to_jianying(
                    args.project,
                    draft_name_prefix=args.draft_name,
                    max_scenes=args.max_scenes,
                    install_to_jianying=bool(args.install),
                    custom_draft_root=args.draft_root or None,
                )
                arts = [rep["portable_stage_dir"]] + ([rep["installed_draft_dir"]] if rep.get("installed_draft_dir") else [])
                emit_and_exit(
                    make_envelope(
                        ok=rep["ok"],
                        project_id=args.project,
                        revision=rev,
                        artifacts=arts,
                        changes=[
                            f"Exported {rep['scene_count']}-shot Jianying draft '{rep['draft_name']}' (installed={rep['installed']})"
                        ],
                        **{k: v for k, v in rep.items() if k != "ok"},
                    )
                )
                return True

    except RevisionConflictError as exc:
        emit_and_exit(
            make_error_envelope(
                error_code="REVISION_CONFLICT",
                reason=str(exc),
                suggested_fixes=["重新读取最新 project.json revision 后重试写入。"],
                project_id=getattr(args, "project", ""),
                revision=exc.actual,
            )
        )
    except ProjectValidationError as exc:
        emit_and_exit(
            make_error_envelope(
                error_code="VALIDATION_ERROR",
                reason=str(exc),
                suggested_fixes=["修复报错的帧边界或缺失资产引用后重试。"],
                project_id=getattr(args, "project", ""),
                errors=exc.report.get("errors"),
            )
        )
    except Exception as exc:
        emit_and_exit(
            make_error_envelope(
                error_code="COMMAND_EXECUTION_ERROR",
                reason=str(exc),
                project_id=getattr(args, "project", ""),
            )
        )
    return True
