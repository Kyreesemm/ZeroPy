# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

import os
import tempfile
import unittest
from pathlib import Path

import yaml

from zeropy.engines.model_manager import (
    ModelStatus,
    PyLingualModelManager,
    sort_python_versions,
)


def _create_fake_hf_repo(models_dir: Path, repo_id: str, payload: bytes = b"x" * 1024, with_snapshot: bool = True):
    repo_dir = models_dir / f"models--{repo_id.replace('/', '--')}"
    blobs = repo_dir / "blobs"
    blobs.mkdir(parents=True, exist_ok=True)
    blob_file = blobs / "abc123"
    blob_file.write_bytes(payload)
    if with_snapshot:
        snap = repo_dir / "snapshots" / "deadbeef"
        snap.mkdir(parents=True, exist_ok=True)
        link = snap / "model.bin"
        os.symlink(blob_file, link)
    return repo_dir


class TestModelManager(unittest.TestCase):

    def _make_manager(self, tmp_path: Path, config: dict) -> PyLingualModelManager:
        models_dir = tmp_path / "models"
        cfg_path = tmp_path / "decompiler_config.yaml"
        cfg_path.write_text(yaml.safe_dump(config), encoding="utf-8")
        manager = PyLingualModelManager(models_dir=models_dir)
        manager.config_path = cfg_path
        return manager

    def test_per_version_config_including_314_and_315(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {
                "v3.14": {
                    "SEGMENTATION_MODEL": {"REPO": "org/py314-seg", "REVISION": "main", "TOKENIZER": "org/py314-tok"},
                    "STATEMENT_MODEL": {"REPO": "org/py314-stmt", "REVISION": "main", "TOKENIZER": "org/py314-stok"},
                },
                "v3.15": {
                    "SEGMENTATION_MODEL": {"REPO": "org/py315-seg", "REVISION": "main", "TOKENIZER": "org/py315-tok"},
                    "STATEMENT_MODEL": {"REPO": "org/py315-stmt", "REVISION": "main", "TOKENIZER": "org/py315-stok"},
                },
            }
            mgr = self._make_manager(Path(tmp), config)
            self.assertEqual(mgr.get_config_architecture(), "per_version")
            self.assertEqual(len(mgr.get_available_models()), 4)

            # empty refs-only dir must NOT count as downloaded
            refs_only = mgr.models_dir / "models--org--py314-seg" / "refs"
            refs_only.mkdir(parents=True)
            (refs_only / "main").write_text("deadbeef", encoding="utf-8")
            mgr._invalidate_cache()
            py314_seg = next(m for m in mgr.get_models_by_python_version("3.14") if m.model_type == "segmenter")
            self.assertEqual(py314_seg.status, ModelStatus.NOT_DOWNLOADED)

    def test_universal_shared_config_and_safe_shared_delete(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {
                "SEGMENTATION_MODEL": {"REPO": "org/shared-seg", "REVISION": "rev1"},
                "STATEMENT_MODEL": {"REPO": "org/shared-stmt", "REVISION": "rev2"},
                "TOKENIZER": {"REPO": "org/shared-tok", "REVISION": "rev3"},
            }
            mgr = self._make_manager(Path(tmp), config)
            self.assertEqual(mgr.get_config_architecture(), "shared")
            models = mgr.get_available_models()
            self.assertEqual(len(models), 2)
            self.assertTrue(all(m.is_shared for m in models))
            self.assertEqual(models[0].tokenizer_repo, "org/shared-tok")

            _create_fake_hf_repo(mgr.models_dir, "org/shared-seg", b"a" * 2048)
            _create_fake_hf_repo(mgr.models_dir, "org/shared-stmt", b"b" * 2048)
            _create_fake_hf_repo(mgr.models_dir, "org/shared-tok", b"t" * 1024)
            mgr._invalidate_cache()

            seg = next(m for m in mgr.get_available_models() if m.model_type == "segmenter")
            stmt = next(m for m in mgr.get_available_models() if m.model_type == "statement")
            self.assertTrue(mgr.delete_model(seg))
            # shared tokenizer must stay because statement model still uses it
            self.assertTrue((mgr.models_dir / "models--org--shared-tok").exists())
            self.assertFalse((mgr.models_dir / "models--org--shared-seg").exists())

            stmt = next(m for m in mgr.get_available_models() if m.model_type == "statement")
            self.assertTrue(mgr.delete_model(stmt))
            self.assertFalse((mgr.models_dir / "models--org--shared-tok").exists())

    def test_shared_lora_adapter_detection_and_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {
                "v3.14": {
                    "STATEMENT_MODEL": {
                        "REPO": "org/shared-stmt",
                        "REVISION": "main",
                        "TOKENIZER": "org/shared-tok",
                        "LORA": {"REPO": "org/lora-314", "REVISION": "v1"},
                    }
                }
            }
            mgr = self._make_manager(Path(tmp), config)
            self.assertEqual(mgr.get_config_architecture(), "shared_lora")

            _create_fake_hf_repo(mgr.models_dir, "org/shared-stmt")
            mgr._invalidate_cache()
            model = mgr.get_available_models()[0]
            self.assertEqual(model.adapter_repo, "org/lora-314")
            self.assertEqual(model.adapter_revision, "v1")
            # backbone alone is not enough when adapter is missing
            self.assertEqual(model.status, ModelStatus.NOT_DOWNLOADED)

            _create_fake_hf_repo(mgr.models_dir, "org/lora-314")
            mgr._invalidate_cache()
            self.assertEqual(mgr.get_available_models()[0].status, ModelStatus.DOWNLOADED)

    def test_deduplicated_symlink_size_calculation(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = {
                "v3.12": {
                    "SEGMENTATION_MODEL": {"REPO": "org/seg", "REVISION": "main", "TOKENIZER": "org/tok"},
                }
            }
            mgr = self._make_manager(Path(tmp), config)
            one_mb = 1024 * 1024
            _create_fake_hf_repo(mgr.models_dir, "org/seg", b"a" * one_mb)
            _create_fake_hf_repo(mgr.models_dir, "org/tok", b"b" * one_mb)
            mgr._invalidate_cache()

            model = mgr.get_available_models()[0]
            size_mb = mgr.get_model_size(model)
            # must be ~2.0 MB, NOT ~4.0 MB double-counted across blobs/ + snapshots/
            self.assertAlmostEqual(size_mb, 2.0, places=2)
            self.assertAlmostEqual(mgr.get_total_size(), 2.0, places=2)

    def test_sort_python_versions_handles_shared(self):
        self.assertEqual(
            sort_python_versions(["3.14", "shared", "3.9", "3.15", "3.10"]),
            ["shared", "3.9", "3.10", "3.14", "3.15"],
        )


if __name__ == "__main__":
    unittest.main()
