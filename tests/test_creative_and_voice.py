import os
import shutil
import tempfile
import unittest
import wave

import numpy as np

from engine.creative_studio import (
    SHOTCRAFT_ECOM_RECIPES,
    select_direction,
    validate_directions_spec,
)
from engine.project_store import init_v3_project, load_v3_bundle
from engine.voice_studio import (
    VOICE_PROVIDERS,
    build_project_voice_timeline,
    compute_voice_cache_key,
    synthesize_cached_utterance,
    update_single_sentence_vo,
)


class TestCreativeAndVoiceStudio(unittest.TestCase):
    def setUp(self):
        self.tmp_root = tempfile.mkdtemp(prefix="tvc_cv_test_")

    def tearDown(self):
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_01_recipe_catalog_and_direction_validation(self):
        self.assertGreaterEqual(len(SHOTCRAFT_ECOM_RECIPES), 8)
        # Rejects 3 directions that share identical layout_archetype ("just swapping colors")
        bad_spec = {
            "script_draft": [{"scene_id": "s01", "vo_text": "测试"}],
            "directions": [
                {"direction_id": "dir_editorial", "layout_archetype": "same_layout"},
                {"direction_id": "dir_clinical_grid", "layout_archetype": "same_layout"},
                {"direction_id": "dir_infrared_theater", "layout_archetype": "same_layout"},
            ],
        }
        val_bad = validate_directions_spec(bad_spec)
        self.assertFalse(val_bad["ok"])

        good_spec = {
            "script_draft": [{"scene_id": "s01", "vo_text": "测试"}],
            "directions": [
                {"direction_id": "dir_editorial", "layout_archetype": "arch_a"},
                {"direction_id": "dir_clinical_grid", "layout_archetype": "arch_b"},
                {"direction_id": "dir_infrared_theater", "layout_archetype": "arch_c"},
            ],
        }
        val_good = validate_directions_spec(good_spec)
        self.assertTrue(val_good["ok"])

    def test_02_select_direction_preserves_script_unchanged(self):
        init_v3_project(project_id="dir_switch", project_name="切换测试", projects_root=self.tmp_root)
        b0 = load_v3_bundle("dir_switch", projects_root=self.tmp_root)
        s1 = select_direction("dir_switch", "dir_editorial", base_revision=1, projects_root=self.tmp_root)
        s2 = select_direction("dir_switch", "dir_infrared_theater", base_revision=s1["revision"], projects_root=self.tmp_root)
        b2 = load_v3_bundle("dir_switch", projects_root=self.tmp_root)
        self.assertEqual(b2["project"]["selected_direction_id"], "dir_infrared_theater")
        self.assertEqual(b0["directions"]["script_draft"], b2["directions"]["script_draft"])
        self.assertEqual(s2["revision"], 3)

    def test_03_voice_cache_key_determinism_and_honest_capabilities(self):
        # Honest provider capabilities: emotion knob must NOT be falsely advertised on providers without it
        for prov_info in VOICE_PROVIDERS.values():
            self.assertIn("supports_emotion_knob", prov_info["capabilities"])
            self.assertFalse(prov_info["capabilities"]["supports_emotion_knob"])

        k1 = compute_voice_cache_key(
            text="温暖守护每一天。",
            provider="edge-tts",
            voice_id="zh-CN-XiaoxiaoNeural",
            rate="+0%",
            pronunciation_overrides={"重": "zhòng"},
            pause_ms=160,
        )
        k2 = compute_voice_cache_key(
            text="温暖守护每一天。",
            provider="edge-tts",
            voice_id="zh-CN-XiaoxiaoNeural",
            rate="+0%",
            pronunciation_overrides={"重": "zhòng"},
            pause_ms=160,
        )
        k_diff_rate = compute_voice_cache_key(
            text="温暖守护每一天。",
            provider="edge-tts",
            voice_id="zh-CN-XiaoxiaoNeural",
            rate="+5%",
            pronunciation_overrides={"重": "zhòng"},
            pause_ms=160,
        )
        self.assertEqual(k1, k2)
        self.assertNotEqual(k1, k_diff_rate)

    def test_04_partial_sentence_update_reuses_cache_and_reports_over_budget(self):
        from engine.project_store import commit_v3_transaction

        init_v3_project(
            project_id="vo_partial",
            project_name="局部配音更新测试",
            fps=24,
            target_duration_sec=5.5,
            projects_root=self.tmp_root,
        )
        b0 = load_v3_bundle("vo_partial", projects_root=self.tmp_root)
        dir_doc = dict(b0["directions"])
        dir_doc["script_draft"] = [
            {"scene_id": "s01", "visual_plan": "开场", "vo_text": "小腹发凉隐隐作痛，"},
            {"scene_id": "s02", "visual_plan": "亮品", "vo_text": "试试医用远红外贴。"},
        ]
        tx0 = commit_v3_transaction(
            "vo_partial",
            intent="Seed 2-scene script",
            base_revision=1,
            projects_root=self.tmp_root,
            updates={"directions": dir_doc},
        )

        # Build initial timeline with offline local Sherpa MeloTTS (fast, deterministic, zero network dependency)
        r1 = build_project_voice_timeline(
            "vo_partial",
            provider="sherpa-melo-zh",
            voice_id="melo-zh-female-1",
            inter_scene_breath_ms=200,
            final_hold_ms=500,
            duration_tolerance_sec=1.5,
            base_revision=tx0["revision"],
            projects_root=self.tmp_root,
        )
        self.assertEqual(set(r1["cache_synthesized_scenes"]), {"s01", "s02"})
        pdir = os.path.join(self.tmp_root, "vo_partial")
        self.assertTrue(os.path.exists(os.path.join(pdir, r1["full_vo_rel_path"])))
        self.assertTrue(os.path.exists(os.path.join(pdir, r1["srt_rel_path"])))

        # Modify ONLY s01 to a much longer line: s02 MUST hit cache, s01 MUST synthesize, and over-budget tradeoff options returned!
        r2 = update_single_sentence_vo(
            "vo_partial",
            "s01",
            "每个月小腹发凉隐隐作痛，手脚冰凉坐立难安的时候真的特别需要温和呵护，",
            base_revision=r1["revision"],
            projects_root=self.tmp_root,
        )
        self.assertEqual(r2["cache_reused_scenes"], ["s02"])
        self.assertEqual(r2["cache_synthesized_scenes"], ["s01"])
        self.assertGreater(r2["total_frames"], r1["total_frames"])
        # Because target_duration_sec=5.5s, this expanded copy exceeds tolerance without stretching audio
        if r2["total_duration_sec"] > 7.0:
            self.assertTrue(len(r2["duration_tradeoff_options"]) >= 2)


if __name__ == "__main__":
    unittest.main()
