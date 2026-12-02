import json
import os
import shutil
import tempfile
import unittest

from engine.event_compiler import compile_project_events
from engine.project_store import commit_v3_transaction, init_v3_project, load_v3_bundle
from engine.shot_card_studio import (
    build_project_shot_cards_and_diagnosis,
    probe_clip_for_diagnosis,
)
from engine.sound_designer import (
    apply_sound_revision,
    build_project_sound_plan,
    render_project_sound_mix,
)
from engine.timeline_compiler import compile_remotion_timeline_props
from engine.voice_studio import build_project_voice_timeline


class TestSoundCardsAndTimelineProps(unittest.TestCase):
    def setUp(self):
        self.tmp_root = tempfile.mkdtemp(prefix="tvc_sqa_test_")

    def tearDown(self):
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_01_corrupt_clip_probe_returns_structured_diagnosis(self):
        missing = probe_clip_for_diagnosis(os.path.join(self.tmp_root, "nope.mp4"))
        self.assertFalse(missing["ok"])
        self.assertEqual(missing["error_code"], "CLIP_FILE_NOT_FOUND")

        corrupt_p = os.path.join(self.tmp_root, "broken.mp4")
        with open(corrupt_p, "wb") as f:
            f.write(b"NOT_A_VALID_MP4_HEADER" * 20)
        corrupt = probe_clip_for_diagnosis(corrupt_p)
        self.assertFalse(corrupt["ok"])
        self.assertEqual(corrupt["error_code"], "CORRUPT_OR_UNREADABLE_MEDIA")

    def test_02_sound_mix_ducking_no_clipping_and_sound_only_invalidation(self):
        init_v3_project(project_id="snd_proj", project_name="声音与分镜卡测试", fps=24, projects_root=self.tmp_root)
        b0 = load_v3_bundle("snd_proj", projects_root=self.tmp_root)
        dir_doc = dict(b0["directions"])
        dir_doc["script_draft"] = [
            {"scene_id": "s01", "visual_plan": "开场", "vo_text": "小腹发凉隐隐作痛，"},
            {"scene_id": "s02", "visual_plan": "核验", "vo_text": "二类医疗器械认证更放心。"},
        ]
        tx0 = commit_v3_transaction(
            "snd_proj",
            intent="Seed script",
            base_revision=1,
            projects_root=self.tmp_root,
            updates={"directions": dir_doc},
        )
        r_vo = build_project_voice_timeline(
            "snd_proj",
            provider="sherpa-melo-zh",
            voice_id="melo-zh-female-1",
            base_revision=tx0["revision"],
            projects_root=self.tmp_root,
        )
        # Set s02 recipe to sc_reg_magnifier_focus so an editorial bell SFX is scheduled
        b1 = load_v3_bundle("snd_proj", projects_root=self.tmp_root)
        sb = dict(b1["storyboard"])
        sb["scenes"][1]["recipe_id"] = "sc_reg_magnifier_focus"
        tx1 = commit_v3_transaction(
            "snd_proj",
            intent="Set s02 recipe",
            base_revision=r_vo["revision"],
            projects_root=self.tmp_root,
            updates={"storyboard": sb},
        )
        r_ev = compile_project_events(
            "snd_proj",
            regenerate_defaults=True,
            base_revision=tx1["revision"],
            projects_root=self.tmp_root,
        )
        r_sp = build_project_sound_plan("snd_proj", base_revision=r_ev["revision"], projects_root=self.tmp_root)
        self.assertGreaterEqual(r_sp["cue_count"], 1)

        mix = render_project_sound_mix("snd_proj", projects_root=self.tmp_root)
        self.assertTrue(mix["ok"])
        self.assertLessEqual(mix["outputs"]["audio_mix"]["peak_dbfs"], -0.95)
        self.assertEqual(mix["outputs"]["audio_mix"]["clipped_samples_before_pcm"], 0)
        self.assertGreater(mix["speech_intelligibility"]["vo_to_bgm_margin_db"], 6.0)

        # Sound-only revision MUST NOT require video re-render
        rev_res = apply_sound_revision(
            "snd_proj",
            bgm_gain_delta_db=-2.0,
            base_revision=r_sp["revision"],
            projects_root=self.tmp_root,
        )
        self.assertFalse(rev_res["video_rerender_required"])
        self.assertEqual(rev_res["invalidated_scopes"], ["sound"])

        # Partial shot card regeneration preserves untouched scene s01 verbatim
        c1 = build_project_shot_cards_and_diagnosis("snd_proj", projects_root=self.tmp_root)
        pdir = os.path.join(self.tmp_root, "snd_proj")
        cards_before = json.loads(open(os.path.join(pdir, c1["shot_cards_json"]), encoding="utf-8").read())["cards"]
        build_project_shot_cards_and_diagnosis(
            "snd_proj",
            only_scene_ids=["s02"],
            revision_notes_by_scene={"s02": {"what_changed": "简化动作"}},
            projects_root=self.tmp_root,
        )
        cards_after = json.loads(open(os.path.join(pdir, c1["shot_cards_json"]), encoding="utf-8").read())["cards"]
        self.assertEqual(cards_before[0], cards_after[0])
        self.assertIn("revision_trace", cards_after[1])

        # Lowres/HD props share identical frame boundaries and cues; plate cleanly toggles plate=True
        props_normal = compile_remotion_timeline_props("snd_proj", plate=False, stage_assets=False, projects_root=self.tmp_root)
        props_plate = compile_remotion_timeline_props("snd_proj", plate=True, stage_assets=False, projects_root=self.tmp_root)
        self.assertEqual(props_normal["totalFrames"], props_plate["totalFrames"])
        self.assertEqual(
            [(s["startFrame"], s["endFrame"]) for s in props_normal["scenes"]],
            [(s["startFrame"], s["endFrame"]) for s in props_plate["scenes"]],
        )
        self.assertFalse(props_normal["plate"])
        self.assertTrue(props_plate["plate"])

        # Verify portable Jianying Pro multi-track draft export (microsecond boundaries + bundled Resources)
        import subprocess
        from engine.jianying_exporter import export_project_to_jianying

        dummy_plate = os.path.join(pdir, "out", "plate_clean_1080x1920.mp4")
        total_dur_s = props_plate["totalFrames"] / 24.0
        subprocess.check_call([
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", f"color=c=beige:s=360x640:r=24:d={total_dur_s:.3f}",
            "-pix_fmt", "yuv420p", dummy_plate,
        ])
        jy_rep = export_project_to_jianying(
            "snd_proj",
            draft_name_prefix="unit_test_jy",
            install_to_jianying=False,
            projects_root=self.tmp_root,
        )
        self.assertTrue(jy_rep["ok"])
        self.assertEqual(jy_rep["scene_count"], 2)
        self.assertEqual(jy_rep["portable_audit"]["missing_media"], [])
        self.assertTrue(jy_rep["portable_audit"]["has_cover"])


if __name__ == "__main__":
    unittest.main()
