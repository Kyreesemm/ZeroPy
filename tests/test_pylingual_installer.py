# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path

from zeropy.engines.pylingual_installer import (
    METADATA_FILE,
    PYLINGUAL_COMMIT,
    PyLingualInstaller,
)


def _build_tarball(path: Path, entries: dict[str, bytes], symlinks: dict[str, str] | None = None) -> None:
    with tarfile.open(path, "w:gz") as tf:
        for name, data in entries.items():
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
        for name, target in (symlinks or {}).items():
            info = tarfile.TarInfo(name=name)
            info.type = tarfile.SYMTYPE
            info.linkname = target
            tf.addfile(info)


class TestPyLingualInstaller(unittest.TestCase):

    def test_extract_keeps_only_runtime_files_and_skips_extras(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive = tmp_path / "pylingual.tar.gz"
            dest = tmp_path / "out"
            _build_tarball(
                archive,
                {
                    "pylingual-11a1516d/pylingual/__init__.py": b"from .decompiler import decompile\n",
                    "pylingual-11a1516d/pylingual/decompiler_config.yaml": b"v3.14: {}\n",
                    "pylingual-11a1516d/LICENSE": b"GPL-3.0\n",
                    "pylingual-11a1516d/demo.gif": b"GIF89a",
                    "pylingual-11a1516d/README.md": b"# PyLingual\n",
                    "pylingual-11a1516d/tests/test_something.py": b"assert True\n",
                    "pylingual-11a1516d/dev_scripts/train.py": b"pass\n",
                    "pylingual-11a1516d/uv.lock": b"lock\n",
                },
                symlinks={"pylingual-11a1516d/pylingual/bad_link": "/etc/passwd"},
            )

            installer = PyLingualInstaller(install_dir=dest)
            installer.extract_archive(archive, dest)

            self.assertTrue((dest / "pylingual" / "__init__.py").is_file())
            self.assertTrue((dest / "pylingual" / "decompiler_config.yaml").is_file())
            self.assertTrue((dest / "LICENSE").is_file())
            self.assertFalse((dest / "demo.gif").exists())
            self.assertFalse((dest / "README.md").exists())
            self.assertFalse((dest / "tests").exists())
            self.assertFalse((dest / "dev_scripts").exists())
            self.assertFalse((dest / "uv.lock").exists())
            self.assertFalse((dest / "pylingual" / "bad_link").exists())

    def test_extract_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive = tmp_path / "bad.tar.gz"
            dest = tmp_path / "out"
            _build_tarball(
                archive,
                {
                    "pylingual-ref/pylingual/__init__.py": b"",
                    "pylingual-ref/pylingual/../../evil.txt": b"boom",
                },
            )

            installer = PyLingualInstaller(install_dir=dest)
            with self.assertRaises(ValueError):
                installer.extract_archive(archive, dest)

    def test_extract_rejects_absolute_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive = tmp_path / "abs.tar.gz"
            dest = tmp_path / "out"
            _build_tarball(
                archive,
                {
                    "/etc/passwd": b"nope",
                    "pylingual-ref/pylingual/__init__.py": b"",
                },
            )

            installer = PyLingualInstaller(install_dir=dest)
            with self.assertRaises(ValueError):
                installer.extract_archive(archive, dest)

    def test_extract_rejects_missing_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            archive = tmp_path / "empty.tar.gz"
            dest = tmp_path / "out"
            _build_tarball(archive, {"pylingual-ref/README.md": b"hi"})

            installer = PyLingualInstaller(install_dir=dest)
            with self.assertRaises(ValueError):
                installer.extract_archive(archive, dest)

    def test_cleanup_extra_files_and_metadata_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            install_dir = Path(tmp) / "pylingual"
            pkg_dir = install_dir / "pylingual"
            pkg_dir.mkdir(parents=True)
            (pkg_dir / "__init__.py").write_text("", encoding="utf-8")
            (pkg_dir / "decompiler_config.yaml").write_text("v3.14: {}\n", encoding="utf-8")
            (install_dir / "LICENSE").write_text("GPL", encoding="utf-8")
            (install_dir / "demo.gif").write_bytes(b"gif")
            (install_dir / "tests").mkdir()
            (install_dir / "tests" / "x.py").write_text("", encoding="utf-8")
            (install_dir / METADATA_FILE).write_text(
                json.dumps({"commit": PYLINGUAL_COMMIT, "tag": "v0.1.0"}),
                encoding="utf-8",
            )

            installer = PyLingualInstaller(install_dir=install_dir)
            self.assertTrue(installer.is_installed())
            self.assertFalse(installer.needs_update())

            removed = installer.cleanup_extra_files()
            self.assertEqual(removed, 2)
            self.assertTrue((install_dir / "pylingual" / "__init__.py").exists())
            self.assertTrue((install_dir / "LICENSE").exists())
            self.assertTrue((install_dir / METADATA_FILE).exists())
            self.assertFalse((install_dir / "demo.gif").exists())
            self.assertFalse((install_dir / "tests").exists())


if __name__ == "__main__":
    unittest.main()
