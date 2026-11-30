"""Unit tests for free local SFX library, event planner, anchor-synced mixer,
natural-language feedback rules, and legacy/offline fallback safety.
"""

from __future__ import annotations

import copy
import json
import os
import tempfile
import unittest

import numpy as np

from engine.audio_mixer import build_preview_audio_wav
from engine.sfx_engine import apply_sfx_feedback, plan_sfx_events, render_sfx_bed
from engine.sfx_library import load_sfx_library

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _sample_cfg() -> dict:
    return {
        "project_id": "unit_test_sfx",
        "template_mode": "ref_frame",
        "layout_mode": "fullscreen",
        "category": "blue_hat",
        "duration": 18.0,
        "fps": 24,
        "cta_arrow": "finale_only",
        "scenes": [
            {
                "id": "s01", "type": "hero_hook", "trans_in": "none",
                "start": 0.0, "end": 4.0,
                "vo_text": "倒水喝牛奶都没啥用",  # mentions 倒水 in subtitle only -> must NOT hallucinate action!
            },
            {
                "id": "s02", "type": "data_hud", "trans_in": "whip_zoom",
                "start": 4.0, "end": 8.0,
                "sub_cues": [{"t": 0.2, "text": "软骨磨损"}],
                "sub_keywords": ["软骨磨损"],
            },
            {
                "id": "s03", "type": "proof_spec", "trans_in": "optical_flash",
                "start": 8.0, "end": 12.0,
                "sub_cues": [{"t": 0.3, "text": "国家蓝帽认证"}],
                "sub_keywords": ["蓝帽认证"],
            },
            {
                "id": "s04", "type": "custom_card", "trans_in": "dissolve",
                "start": 12.0, "end": 15.0,
                "counter_badge": {"value": 3, "suffix": "粒", "label": "每次3粒"},
                "sfx_actions": [{"t": 0.8, "action": "page", "tags": ["page", "paper"], "required": True}],
            },
            {
                "id": "s05", "type": "brand_finale", "trans_in": "dissolve",
                "start": 15.0, "end": 18.0,
            },
        ],
        "audio": {
            "enable_bgm": False,
            "enable_sfx": True,
            "enable_vo": False,
            "sfx_scale": 0.95,
        },
    }


class TestSfxEngine(unittest.TestCase):
    def test_01_library_loaded_and_covers_all_categories(self):
        lib = load_sfx_library(REPO_ROOT)
        self.assertTrue(lib["ok"], "Local SFX library must be synced and available")
        self.assertGreaterEqual(lib["available_count"], 12)
        cats = {a["category"] for a in lib["assets"]}
        for required_cat in ("transition", "text_card", "emphasis", "action", "ambience", "ending"):
            self.assertIn(required_cat, cats)
        for a in lib["assets"]:
            self.assertTrue(os.path.exists(a["abs_path"]))
            self.assertTrue(a.get("sha256"))
            self.assertTrue(a.get("license_name"))
            self.assertGreater(a.get("duration", 0), 0.05)

    def test_02_event_mapping_no_subtitle_action_hallucination_and_deterministic(self):
        cfg = _sample_cfg()
        with tempfile.TemporaryDirectory() as td:
            p1 = plan_sfx_events(td, cfg, REPO_ROOT, save_plan=True)
            p2 = plan_sfx_events(td, cfg, REPO_ROOT, save_plan=True)
            self.assertTrue(os.path.exists(os.path.join(td, "out", "sfx_plan.json")))

            # No action event hallucinated on s01 despite subtitle mentioning 倒水
            s01_actions = [e for e in p1["events"] if e["scene_id"] == "s01" and e["event_type"] == "action"]
            self.assertEqual(s01_actions, [])

            # Explicit visual action on s04 IS mapped
            s04_actions = [e for e in p1["events"] if e["scene_id"] == "s04" and e["event_type"] == "action"]
            self.assertEqual(len(s04_actions), 1)
            self.assertEqual(s04_actions[0]["status"], "selected")

            # Deterministic across repeated runs
            ids1 = [(e["event_id"], e.get("asset_id")) for e in p1["events"]]
            ids2 = [(e["event_id"], e.get("asset_id")) for e in p2["events"]]
            self.assertEqual(ids1, ids2)

            # Covers transitions, text/card, emphasis, action, ending, cta
            ev_types = {e["event_type"] for e in p1["events"] if e["status"] == "selected"}
            for t in ("transition", "transition_reveal", "text_card", "emphasis", "action", "ending", "cta"):
                self.assertIn(t, ev_types)

    def test_03_anchor_alignment_and_boundary_clamping(self):
        cfg = _sample_cfg()
        # Add an event right at t=0.05 to verify pre-roll clamping doesn't crash or go negative
        cfg["scenes"][0]["counter_badge"] = {"value": 1, "label": "test"}
        with tempfile.TemporaryDirectory() as td:
            sr = 44100
            target_n = int(cfg["duration"] * sr)
            bed, plan = render_sfx_bed(td, cfg, REPO_ROOT, target_n, sr, sfx_scale=1.0)
            self.assertEqual(bed.shape, (target_n, 2))
            self.assertLessEqual(float(np.max(np.abs(bed))), 0.90)

            for ev in plan["events"]:
                if ev["status"] == "selected" and "placed_start" in ev:
                    self.assertGreaterEqual(ev["placed_start"], 0.0)
                    self.assertLessEqual(ev["placed_end"], cfg["duration"] + 0.001)
                    # Check anchor sync accuracy (< 1 output frame at 24fps = 0.0417s) when not clamped at t=0
                    expected_start = ev["target_time"] - (ev["sync_anchor"] - ev["trim_start"])
                    if expected_start >= 0.0:
                        self.assertAlmostEqual(ev["placed_start"], expected_start, delta=0.005)

    def test_04_feedback_rules_and_scene_override(self):
        cfg = _sample_cfg()
        with tempfile.TemporaryDirectory() as td:
            p0 = plan_sfx_events(td, cfg, REPO_ROOT, save_plan=True)
            trans_before = sum(1 for e in p0["events"] if e["event_type"].startswith("transition"))

            r1 = apply_sfx_feedback(td, cfg, "转场太密，太像游戏了，强调音太重盖住人声", REPO_ROOT)
            self.assertEqual(cfg["audio"]["sfx_prefs"]["transition_density"], "major_only")
            self.assertIn("game", cfg["audio"]["sfx_prefs"]["style_avoid"])
            self.assertLess(cfg["audio"]["sfx_prefs"]["emphasis_gain_scale"], 1.0)

            p1 = plan_sfx_events(td, cfg, REPO_ROOT, save_plan=True)
            trans_after = sum(1 for e in p1["events"] if e["event_type"].startswith("transition"))
            self.assertLessEqual(trans_after, trans_before)

            # Scene-specific override should only change s03 and preserve other scenes
            s02_before = next(e["asset_id"] for e in p1["events"] if e["scene_id"] == "s02" and e["event_type"] == "emphasis")
            s03_before = next(e["asset_id"] for e in p1["events"] if e["scene_id"] == "s03" and e["event_type"] == "emphasis")
            apply_sfx_feedback(td, cfg, "第三幕换个柔一点的", REPO_ROOT)
            p2 = plan_sfx_events(td, cfg, REPO_ROOT, save_plan=True)
            s02_after = next(e["asset_id"] for e in p2["events"] if e["scene_id"] == "s02" and e["event_type"] == "emphasis")
            s03_after = next(e["asset_id"] for e in p2["events"] if e["scene_id"] == "s03" and e["event_type"] == "emphasis")
            self.assertEqual(s02_before, s02_after)
            self.assertNotEqual(s03_before, s03_after)

    def test_05_disable_sfx_and_missing_library_fallback(self):
        cfg = _sample_cfg()
        cfg["audio"]["enable_sfx"] = False
        with tempfile.TemporaryDirectory() as td:
            wav = build_preview_audio_wav(td, cfg)
            self.assertTrue(os.path.exists(wav))

        # Offline / missing manifest fallback must stay silent and log library_ok=False (never crash)
        cfg2 = copy.deepcopy(_sample_cfg())
        with tempfile.TemporaryDirectory() as empty_repo, tempfile.TemporaryDirectory() as td2:
            bed, plan = render_sfx_bed(td2, cfg2, empty_repo, int(44100 * 5.0), 44100)
            self.assertFalse(plan["library_ok"])
            self.assertEqual(float(np.max(np.abs(bed))), 0.0)


if __name__ == "__main__":
    unittest.main()
