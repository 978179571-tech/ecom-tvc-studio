import os
import shutil
import tempfile
import unittest

from PIL import Image

from engine.asset_manager import import_assets_to_project
from engine.migrator import migrate_legacy_project
from engine.project_store import (
    PROJECTS_ROOT,
    ProjectValidationError,
    RevisionConflictError,
    commit_v3_transaction,
    init_v3_project,
    load_v3_bundle,
    undo_v3_project,
)
from engine.validator import validate_v3_project


class TestV3ProjectStoreAndMigration(unittest.TestCase):
    def setUp(self):
        self.tmp_root = tempfile.mkdtemp(prefix="tvc_v3_test_")

    def tearDown(self):
        shutil.rmtree(self.tmp_root, ignore_errors=True)

    def test_01_init_transaction_conflict_and_undo_with_asset_refs(self):
        res = init_v3_project(
            project_id="test_patch",
            project_name="测试远红外贴",
            projects_root=self.tmp_root,
        )
        self.assertEqual(res["project"]["revision"], 1)
        self.assertTrue(res["validation"]["ok"])

        # Create a dummy PNG with alpha padding and import it
        sample_png = os.path.join(self.tmp_root, "box.png")
        im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
        for x in range(40, 160):
            for y in range(30, 170):
                im.putpixel((x, y), (200, 40, 80, 255))
        im.save(sample_png, "PNG")

        imp = import_assets_to_project(
            "test_patch",
            [sample_png],
            role="official_packshot",
            base_revision=1,
            projects_root=self.tmp_root,
        )
        self.assertEqual(imp["revision"], 2)
        # Should import untouched original + derived tight cutout
        self.assertEqual(imp["imported_count"], 2)
        orig_id = imp["imported_assets"][0]["asset_id"]

        # Add a valid 2-scene storyboard referencing orig_id
        tx3 = commit_v3_transaction(
            "test_patch",
            intent="Add 2-scene storyboard",
            base_revision=2,
            projects_root=self.tmp_root,
            updates={
                "storyboard": {
                    "schema_version": 3,
                    "fps": 24,
                    "total_frames": 144,
                    "scenes": [
                        {
                            "scene_id": "s01",
                            "start_frame": 0,
                            "end_frame": 72,
                            "source_mode": "remotion_motion",
                            "asset_id": orig_id,
                            "vo_text": "第一句文案",
                        },
                        {
                            "scene_id": "s02",
                            "start_frame": 72,
                            "end_frame": 144,
                            "source_mode": "remotion_motion",
                            "asset_id": orig_id,
                            "vo_text": "第二句文案",
                        },
                    ],
                }
            },
        )
        self.assertEqual(tx3["revision"], 3)

        # Stale base_revision MUST raise RevisionConflictError
        with self.assertRaises(RevisionConflictError):
            commit_v3_transaction(
                "test_patch",
                intent="Stale write",
                base_revision=2,
                projects_root=self.tmp_root,
                updates={"project": {"selected_direction_id": "dir_a"}},
            )

        # Undo rev 3 -> restores rev 2 empty storyboard while keeping raw asset file on disk
        undone = undo_v3_project("test_patch", base_revision=3, projects_root=self.tmp_root)
        self.assertEqual(undone["restored_state_revision"], 2)
        bundle_after = load_v3_bundle("test_patch", projects_root=self.tmp_root)
        self.assertEqual(len(bundle_after["storyboard"]["scenes"]), 0)
        # Raw file on disk must NOT be deleted on undo
        pdir = bundle_after["project_dir"]
        self.assertTrue(os.path.exists(os.path.join(pdir, imp["imported_assets"][0]["rel_path"])))

    def test_02_timeline_validation_catches_negative_overlap_gap_and_dangling_asset(self):
        init_v3_project(project_id="val_proj", project_name="校验测试", projects_root=self.tmp_root)

        # Attempting to commit overlapping / negative / dangling asset scenes rolls back atomically
        with self.assertRaises(ProjectValidationError) as ctx:
            commit_v3_transaction(
                "val_proj",
                intent="Bad timeline",
                base_revision=1,
                projects_root=self.tmp_root,
                updates={
                    "storyboard": {
                        "schema_version": 3,
                        "fps": 24,
                        "total_frames": 100,
                        "scenes": [
                            {"scene_id": "s01", "start_frame": 0, "end_frame": 50, "asset_id": "non_existent"},
                            {"scene_id": "s02", "start_frame": 45, "end_frame": 40, "asset_id": ""},
                            {"scene_id": "s03", "start_frame": 60, "end_frame": 90, "asset_id": ""},
                        ],
                    }
                },
            )
        codes = {e["code"] for e in ctx.exception.report["errors"]}
        self.assertIn("DANGLING_ASSET_REF", codes)
        self.assertIn("TIMELINE_OVERLAP", codes)
        self.assertIn("NON_POSITIVE_SCENE_DURATION", codes)
        self.assertIn("TIMELINE_GAP", codes)

        # Verify atomic rollback preserved revision=1 clean state
        b = load_v3_bundle("val_proj", projects_root=self.tmp_root)
        self.assertEqual(b["project"]["revision"], 1)
        self.assertTrue(validate_v3_project(b["project_dir"])["ok"])

    def test_03_legacy_sanjin_dry_run_and_copy_migration(self):
        # Copy real built-in legacy demo `sanjin-antang` config into temp root to test non-destructive migration
        real_sanjin = os.path.join(PROJECTS_ROOT, "sanjin-antang")
        tmp_sanjin = os.path.join(self.tmp_root, "sanjin-antang")
        os.makedirs(tmp_sanjin, exist_ok=True)
        shutil.copy2(os.path.join(real_sanjin, "project.json"), os.path.join(tmp_sanjin, "project.json"))

        dry = migrate_legacy_project("sanjin-antang", dry_run=True, projects_root=self.tmp_root)
        self.assertTrue(dry["ok"])
        self.assertTrue(dry["dry_run"])
        self.assertEqual(dry["mapping"]["scene_count_before"], dry["mapping"]["scene_count_after"])
        self.assertGreater(dry["mapping"]["scene_count_after"], 0)
        self.assertFalse(os.path.exists(os.path.join(self.tmp_root, "sanjin-antang_v3")))

        real_mig = migrate_legacy_project("sanjin-antang", dry_run=False, projects_root=self.tmp_root)
        self.assertTrue(real_mig["ok"])
        self.assertTrue(real_mig["validation"]["ok"])
        self.assertTrue(os.path.exists(os.path.join(self.tmp_root, "sanjin-antang_v3", "project.json")))
        # Original legacy project untouched
        orig_cfg = open(os.path.join(tmp_sanjin, "project.json"), encoding="utf-8").read()
        self.assertNotIn('"schema_version": 3', orig_cfg)

        # Also test v2.3 `scenes` schema migration using examples/demo_hjdd_project.json
        repo_root = os.path.dirname(PROJECTS_ROOT)
        tmp_hjdd = os.path.join(self.tmp_root, "demo_hjdd")
        os.makedirs(tmp_hjdd, exist_ok=True)
        shutil.copy2(os.path.join(repo_root, "examples", "demo_hjdd_project.json"), os.path.join(tmp_hjdd, "project.json"))
        mig_v2 = migrate_legacy_project("demo_hjdd", dry_run=False, projects_root=self.tmp_root)
        self.assertTrue(mig_v2["ok"])
        self.assertEqual(mig_v2["mapping"]["scene_count_after"], 10)
        self.assertTrue(mig_v2["validation"]["ok"])


if __name__ == "__main__":
    unittest.main()
