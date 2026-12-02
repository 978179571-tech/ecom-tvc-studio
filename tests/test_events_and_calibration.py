import os
import shutil
import tempfile
import unittest

from engine.event_compiler import (
    build_and_verify_sync_calibration_clip,
    compile_project_events,
)
from engine.project_store import commit_v3_transaction, init_v3_project, load_v3_bundle


class TestEventsAndCalibration(unittest.TestCase):
    def setUp(self):
        self.tmp_root = tempfile.mkdtemp(prefix="tvc_ev_test_")

    def tearDown(self):
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def _seed_project_with_known_alignment(self, pid: str = "ev_proj"):
        init_v3_project(project_id=pid, project_name="事件对齐测试", fps=24, projects_root=self.tmp_root)
        sb = {
            "schema_version": 3,
            "fps": 24,
            "total_frames": 120,
            "scenes": [
                {
                    "scene_id": "s01",
                    "start_frame": 0,
                    "end_frame": 60,
                    "vo_text": "温暖贴片，给小腹温暖守护。",
                    "source_mode": "placeholder",
                    "recipe_id": "sc_live_clip_stage",
                    "cues": [{"cue_id": "c1", "text": "温暖贴片给小腹温暖守护", "start_frame": 2, "end_frame": 50}],
                },
                {
                    "scene_id": "s02",
                    "start_frame": 60,
                    "end_frame": 120,
                    "vo_text": "二类医疗器械认证更放心。",
                    "source_mode": "placeholder",
                    "recipe_id": "sc_reg_magnifier_focus",
                    "cues": [{"cue_id": "c2", "text": "二类医疗器械认证更放心", "start_frame": 2, "end_frame": 50}],
                },
            ],
        }
        va = {
            "schema_version": 3,
            "fps": 24,
            "alignments": [
                {
                    "alignment_id": "vo_s01",
                    "scene_id": "s01",
                    "vo_text": "温暖贴片，给小腹温暖守护。",
                    "source": "word_boundary",
                    "confidence": 0.98,
                    "lead_trim_ms": 140.0,
                    "tail_trim_ms": 90.0,
                    "vo_project_start_ms": 125.0,
                    "tokens": [
                        {"span_id": "w01", "text": "温暖", "char_range": [0, 2], "project_offset_ms": 125.0, "duration_ms": 260.0},
                        {"span_id": "w02", "text": "贴片", "char_range": [2, 4], "project_offset_ms": 385.0, "duration_ms": 280.0},
                        {"span_id": "w03", "text": "给", "char_range": [5, 6], "project_offset_ms": 820.0, "duration_ms": 150.0},
                        {"span_id": "w04", "text": "小腹", "char_range": [6, 8], "project_offset_ms": 970.0, "duration_ms": 280.0},
                        {"span_id": "w05", "text": "温暖", "char_range": [8, 10], "project_offset_ms": 1250.0, "duration_ms": 300.0},
                        {"span_id": "w06", "text": "守护", "char_range": [10, 12], "project_offset_ms": 1550.0, "duration_ms": 320.0},
                    ],
                },
                {
                    "alignment_id": "vo_s02",
                    "scene_id": "s02",
                    "vo_text": "二类医疗器械认证更放心。",
                    "source": "char_proportional_adapter",
                    "confidence": 0.78,  # triggers LOW_CONFIDENCE_ALIGNMENT warning
                    "lead_trim_ms": 60.0,
                    "tail_trim_ms": 60.0,
                    "vo_project_start_ms": 2600.0,
                    "tokens": [
                        {"span_id": "w01", "text": "二类", "char_range": [0, 2], "project_offset_ms": 2600.0, "duration_ms": 250.0},
                        {"span_id": "w02", "text": "医疗", "char_range": [2, 4], "project_offset_ms": 2850.0, "duration_ms": 250.0},
                        {"span_id": "w03", "text": "器械", "char_range": [4, 6], "project_offset_ms": 3100.0, "duration_ms": 250.0},
                        {"span_id": "w04", "text": "认证", "char_range": [6, 8], "project_offset_ms": 3350.0, "duration_ms": 250.0},
                    ],
                },
            ],
        }
        tx = commit_v3_transaction(
            pid,
            intent="Seed storyboard and alignment",
            base_revision=1,
            projects_root=self.tmp_root,
            updates={"storyboard": sb, "voice_alignment": va},
        )
        return tx["revision"]

    def test_01_repeated_word_cross_token_unmatched_and_override(self):
        rev = self._seed_project_with_known_alignment("ev_proj")
        custom_events = [
            # 1st occurrence of "温暖" -> 125ms -> round(0.125*24) = frame 3
            {
                "event_id": "ev_warm_1",
                "scene_id": "s01",
                "anchor": {"kind": "keyword", "keyword": "温暖", "occurrence": 1},
                "offset_ms": 0.0,
                "visual_action": {"type": "subtitle_keyword", "keyword": "温暖"},
            },
            # 2nd occurrence of "温暖" -> 1250ms -> round(1.250*24) = frame 30 (NOT frame 3!)
            {
                "event_id": "ev_warm_2",
                "scene_id": "s01",
                "anchor": {"kind": "keyword", "keyword": "温暖", "occurrence": 2},
                "offset_ms": 0.0,
                "visual_action": {"type": "subtitle_keyword", "keyword": "温暖"},
            },
            # Cross-token keyword spanning w01+w02+w03 ("二类医疗器械") -> starts at 2600ms, ends at 3350ms
            {
                "event_id": "ev_cross_tok",
                "scene_id": "s02",
                "anchor": {"kind": "keyword", "keyword": "二类医疗器械", "occurrence": 1},
                "offset_ms": 0.0,
                "visual_action": {"type": "reg_loupe_lock", "target": "approval"},
            },
            # Unmatched keyword -> MUST NOT fall back to frame 0!
            {
                "event_id": "ev_missing",
                "scene_id": "s01",
                "anchor": {"kind": "keyword", "keyword": "不存在的词", "occurrence": 1},
                "offset_ms": 0.0,
            },
            # Manual override ms -> 1500.0ms -> frame 36
            {
                "event_id": "ev_manual",
                "scene_id": "s01",
                "anchor": {"kind": "keyword", "keyword": "不存在的词", "occurrence": 1},
                "manual_override_ms": 1500.0,
            },
        ]
        rep = compile_project_events(
            "ev_proj",
            custom_events=custom_events,
            base_revision=rev,
            projects_root=self.tmp_root,
        )
        by_id = {e["event_id"]: e for e in rep["events"]}
        self.assertEqual(by_id["ev_warm_1"]["compiled_frame"], 3)
        self.assertEqual(by_id["ev_warm_2"]["compiled_frame"], 30)
        self.assertEqual(by_id["ev_cross_tok"]["compiled_project_ms"], 2600.0)
        self.assertGreaterEqual(by_id["ev_cross_tok"]["compiled_end_ms"], 3350.0)
        self.assertFalse(by_id["ev_missing"]["resolved"])
        self.assertIsNone(by_id["ev_missing"]["compiled_frame"])
        self.assertTrue(by_id["ev_manual"]["resolved"])
        self.assertEqual(by_id["ev_manual"]["compiled_frame"], 36)

        warn_codes = {w["code"] for w in rep["warnings"]}
        self.assertIn("UNMATCHED_EVENT_ANCHOR", warn_codes)
        self.assertIn("LOW_CONFIDENCE_ALIGNMENT", warn_codes)

    def test_02_scene_duration_shift_recomputes_downstream_scene_events(self):
        rev = self._seed_project_with_known_alignment("ev_shift")
        ev_spec = [
            {
                "event_id": "s02_card",
                "scene_id": "s02",
                "anchor": {"kind": "scene_frame", "offset_frames": 10},
                "offset_ms": 0.0,
            }
        ]
        r1 = compile_project_events("ev_shift", custom_events=ev_spec, base_revision=rev, projects_root=self.tmp_root)
        self.assertEqual(r1["events"][0]["compiled_frame"], 70)

        # Extend s01 from [0,60) to [0,84), shifting s02 to [84,144)
        b = load_v3_bundle("ev_shift", projects_root=self.tmp_root)
        sb = dict(b["storyboard"])
        sb["scenes"][0]["end_frame"] = 84
        sb["scenes"][1]["start_frame"] = 84
        sb["scenes"][1]["end_frame"] = 144
        tx = commit_v3_transaction(
            "ev_shift",
            intent="Extend s01 by 24 frames",
            base_revision=r1["revision"],
            projects_root=self.tmp_root,
            updates={"storyboard": sb},
        )
        r2 = compile_project_events("ev_shift", base_revision=tx["revision"], projects_root=self.tmp_root)
        self.assertEqual(r2["events"][0]["compiled_frame"], 94)

    def test_03_controlled_av_sync_calibration_within_one_frame(self):
        cal_dir = os.path.join(self.tmp_root, "calib")
        rep = build_and_verify_sync_calibration_clip(
            cal_dir,
            fps=24,
            total_frames=48,
            target_flash_frame=24,
            sfx_sync_anchor_ms=125.0,
        )
        self.assertTrue(rep["ok"], msg=f"AV sync exceeded 1 frame: {rep}")
        self.assertEqual(rep["measured_flash_frame"], 24)
        self.assertLessEqual(rep["residual_sync_error_frames"], 1.0)
        self.assertTrue(os.path.exists(rep["calibration_mp4"]))


if __name__ == "__main__":
    unittest.main()
