# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

import struct
import tempfile
import unittest
from pathlib import Path

from zeropy.engines.decompiler import DecompilerEngine
from zeropy.utils.file_detector import (
    FileType,
    detect_file_type,
    get_python_version_from_magic,
)


class TestFileDetectorAndSelection(unittest.TestCase):

    def test_python_magic_versions_including_313_314_315(self):
        self.assertEqual(get_python_version_from_magic(b"\xa7\x0d\x0d\x0a"), "3.11")
        self.assertEqual(get_python_version_from_magic(b"\xcb\x0d\x0d\x0a"), "3.12")
        self.assertEqual(get_python_version_from_magic(struct.pack("<H", 3571) + b"\x0d\x0a"), "3.13")
        self.assertEqual(get_python_version_from_magic(struct.pack("<H", 3627) + b"\x0d\x0a"), "3.14")
        self.assertEqual(get_python_version_from_magic(struct.pack("<H", 3666) + b"\x0d\x0a"), "3.15")
        # pre-release magic ranges
        self.assertEqual(get_python_version_from_magic(struct.pack("<H", 3624) + b"\x0d\x0a"), "3.14")
        self.assertEqual(get_python_version_from_magic(struct.pack("<H", 3660) + b"\x0d\x0a"), "3.15")
        self.assertEqual(get_python_version_from_magic(b"\x33\x0d\x0d\x0a"), "3.6/3.0")
        self.assertIsNone(get_python_version_from_magic(b"\x00"))

    def test_detect_file_type_for_modern_pyc(self):
        with tempfile.TemporaryDirectory() as tmp:
            for magic_int in (3571, 3627, 3666):
                p = Path(tmp) / f"sample_{magic_int}.pyc"
                p.write_bytes(struct.pack("<H", magic_int) + b"\x0d\x0a" + b"\x00" * 12)
                self.assertEqual(detect_file_type(p), FileType.PYTHON_BYTECODE)

    def test_select_engine_handles_ambiguous_and_modern_versions(self):
        eng = DecompilerEngine()
        with tempfile.TemporaryDirectory() as tmp:
            for magic_bytes, expected in (
                (b"\x33\x0d\x0d\x0a", "uncompyle6" if eng.uncompyle6_available else "pylingual"),
                (struct.pack("<H", 3627) + b"\x0d\x0a", "pylingual" if eng.pylingual_path else "uncompyle6"),
                (struct.pack("<H", 3666) + b"\x0d\x0a", "pylingual" if eng.pylingual_path else "uncompyle6"),
            ):
                p = Path(tmp) / "test.pyc"
                p.write_bytes(magic_bytes + b"\x00" * 12)
                self.assertEqual(eng.select_engine(p, "auto"), expected)
                self.assertEqual(eng.select_engine(p, "uncompyle6"), "uncompyle6")


if __name__ == "__main__":
    unittest.main()
