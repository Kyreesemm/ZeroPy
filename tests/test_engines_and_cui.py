# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

import io
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from rich.console import Console

from zeropy.cui import menu, settings_ui
from zeropy.engines.decompiler import DecompilerEngine
from zeropy.engines.extractor import ExtractorEngine
from zeropy.utils.file_detector import (
    FileType,
    detect_file_type,
    get_file_metadata,
    get_python_version_from_magic,
)


class TestEnginesAndExtractors(unittest.TestCase):

    def test_available_engines_and_extractors_schema(self):
        dec = DecompilerEngine()
        engines = dec.get_available_engines()
        for name in ("pylingual", "pycdc", "decompyle3", "uncompyle6", "disasm"):
            self.assertIn(name, engines)
            self.assertIn("available", engines[name])
            self.assertIn("versions", engines[name])
            self.assertIn("detail", engines[name])
        self.assertTrue(engines["disasm"]["available"])
        self.assertTrue(engines["uncompyle6"]["available"])

        ext = ExtractorEngine()
        extractors = ext.get_available_extractors()
        for name in ("pyinstaller", "cx_freeze", "py2exe"):
            self.assertIn(name, extractors)
            self.assertIn("available", extractors[name])

    def test_legacy_python_magic_numbers(self):
        self.assertEqual(get_python_version_from_magic(b"\xf3\x03\x0d\x0a"), "2.7")
        self.assertEqual(get_python_version_from_magic(b"\xd1\xf2\x0d\x0a"), "2.6")
        self.assertEqual(get_python_version_from_magic(b"\x99\x4e\x0d\x0a"), "1.5")

    def test_select_engine_legacy_python27(self):
        dec = DecompilerEngine()
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "old27.pyc"
            p.write_bytes(b"\xf3\x03\x0d\x0a" + b"\x00" * 8)
            self.assertEqual(detect_file_type(p), FileType.PYTHON_BYTECODE)
            self.assertEqual(dec.select_engine(p, "auto"), "uncompyle6")

    def test_disasm_engine_on_sample_pyc(self):
        sample = Path(__file__).parent.parent / "trains" / "timer_no_theme.pyc"
        if not sample.exists():
            self.skipTest("sample timer_no_theme.pyc not present")
        dec = DecompilerEngine()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.py"
            self.assertTrue(dec.decompile(sample, out, engine="disasm"))
            text = out.read_text(encoding="utf-8")
            self.assertIn("# Disassembled with xdis", text)
            self.assertIn("timer_no_theme.py", text)

    def test_cx_freeze_py2exe_and_nuitka_extractors(self):
        ext = ExtractorEngine()
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)

            # cx_Freeze sibling library.zip
            exe = t / "app.exe"
            exe.write_bytes(b"MZ" + b"\x00" * 80 + b"cx_Freeze")
            with zipfile.ZipFile(t / "library.zip", "w") as zf:
                zf.writestr("pkg/mod.pyc", struct.pack("<H", 3531) + b"\x0d\x0a" + b"\x00" * 12)
            out_cx = t / "out_cx"
            self.assertTrue(ext.extract(exe, out_cx))
            self.assertTrue((out_cx / "pkg" / "mod.pyc").is_file())

            # py2exe embedded zip payload
            zbuf = t / "payload.zip"
            with zipfile.ZipFile(zbuf, "w") as zf:
                zf.writestr("main.pyc", b"\xf3\x03\x0d\x0a" + b"\x00" * 8)
            p2e = t / "legacy.exe"
            p2e.write_bytes(b"MZ" + b"\x00" * 100 + b"py2exe" + zbuf.read_bytes())
            out_p2e = t / "out_p2e"
            self.assertTrue(ext.extract(p2e, out_p2e))
            self.assertTrue((out_p2e / "main.pyc").is_file())

            # Nuitka binary -> returns False cleanly without crashing
            nuitka = t / "native.exe"
            nuitka.write_bytes(b"MZ" + b"\x00" * 100 + b"__nuitka__")
            self.assertFalse(ext.extract(nuitka, t / "out_nuitka"))

    def test_pyarmor_and_cython_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            armored = t / "secret.py"
            armored.write_text("from pyarmor_runtime_000000 import __pyarmor__\n", encoding="utf-8")
            self.assertEqual(get_file_metadata(armored).get("obfuscator"), "PyArmor")

            cy = t / "fast.cp312-win_amd64.pyd"
            cy.write_bytes(b"MZ" + b"\x00" * 64 + b"__pyx_init_fast")
            self.assertEqual(get_file_metadata(cy).get("compiler"), "Cython")

    def test_settings_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config.json"
            with patch.object(settings_ui, "get_config_path", return_value=cfg):
                defaults = settings_ui.load_settings()
                self.assertEqual(defaults["general"]["default_engine"], "auto")
                defaults["general"]["default_engine"] = "disasm"
                settings_ui.save_settings(defaults)
                reloaded = settings_ui.load_settings()
                self.assertEqual(reloaded["general"]["default_engine"], "disasm")

    def test_analyze_panel_aligns_all_values_uniformly(self):
        sample = Path(__file__).parent.parent / "trains" / "timer_no_theme.pyc"
        if not sample.exists():
            self.skipTest("sample timer_no_theme.pyc not present")
        rec = Console(file=io.StringIO(), record=True, width=90, highlight=False)
        with patch.object(menu, "console", rec), \
             patch.object(menu, "get_file_path", return_value=sample.resolve()), \
             patch.object(rec, "clear"), \
             patch.object(rec, "input", return_value=""):
            menu.mode_analyze()
        text = rec.export_text()
        # check value column positions for File Name and Python Version match
        fn_line = next(l for l in text.splitlines() if "File Name" in l)
        pv_line = next(l for l in text.splitlines() if "Python Version" in l)
        self.assertEqual(fn_line.index("timer_no_theme.pyc"), pv_line.index("3.11"))


if __name__ == "__main__":
    unittest.main()
