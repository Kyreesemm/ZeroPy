# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

import io
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Optional
from zeropy.utils.logger import get_logger


logger = get_logger()


class ExtractorEngine:

    def __init__(self):
        self.extractor_path = self._find_extractor()

    def _find_extractor(self) -> Optional[Path]:
        # locate pyinstxtractor in sources directory
        sources_dir = Path(__file__).parent.parent.parent / "sources"

        # check for pyinstxtractor-ng first (preferred)
        ng_path = sources_dir / "pyinstxtractor-ng" / "pyinstxtractor_ng.py"
        if ng_path.exists():
            return ng_path

        # fallback to original pyinstxtractor
        orig_path = sources_dir / "pyinstxtractor" / "pyinstxtractor.py"
        if orig_path.exists():
            return orig_path

        logger.warning("pyinstxtractor not found in sources/")
        return None

    def get_available_extractors(self) -> dict[str, dict]:
        # return extractor availability status for cli/cui displays
        return {
            'pyinstaller': {
                'available': self.extractor_path is not None,
                'detail': self.extractor_path.name if self.extractor_path else 'not found in sources/',
            },
            'cx_freeze': {
                'available': True,
                'detail': 'built-in (zipfile)',
            },
            'py2exe': {
                'available': True,
                'detail': 'built-in (zipfile)',
            },
        }

    def _safe_extract_zip(self, zf: zipfile.ZipFile, output_dir: Path) -> int:
        # extract zip entries safely, preventing path traversal
        output_resolved = output_dir.resolve()
        extracted_count = 0

        for member in zf.infolist():
            member_path = (output_dir / member.filename).resolve()
            if not str(member_path).startswith(str(output_resolved)):
                logger.warning(f"Skipping unsafe zip entry: {member.filename}")
                continue
            zf.extract(member, output_dir)
            extracted_count += 1

        return extracted_count

    def _find_cx_freeze_zip(self, target: Path) -> Optional[Path]:
        # detect target zip or sibling library.zip for cx_freeze apps
        if target.suffix.lower() == '.zip' or target.name.lower() == 'library.zip':
            return target

        candidates = [
            target.parent / 'library.zip',
            target.parent / 'lib' / 'library.zip',
        ]
        for candidate in candidates:
            if candidate.is_file():
                return candidate

        return None

    def _extract_cx_freeze(self, zip_path: Path, output_dir: Path) -> bool:
        output_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Extracting cx_Freeze archive: {zip_path.name}")

        try:
            with zipfile.ZipFile(zip_path, 'r') as zf:
                count = self._safe_extract_zip(zf, output_dir)
            logger.info(f"Extracted {count} entries from {zip_path.name}")
            return True
        except Exception as e:
            logger.error(f"cx_Freeze extraction error: {e}")
            return False

    def _extract_py2exe(self, target: Path, data: bytes, output_dir: Path) -> bool:
        output_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Extracting embedded py2exe zip payload from {target.name}...")

        # try opening target directly with zipfile first (handles appended overlays)
        try:
            with zipfile.ZipFile(target, 'r') as zf:
                count = self._safe_extract_zip(zf, output_dir)
            logger.info(f"Extracted {count} entries from py2exe payload")
            return True
        except zipfile.BadZipFile:
            pass
        except Exception as e:
            logger.error(f"py2exe extraction error: {e}")
            return False

        # fallback: slice from embedded zip local file header
        zip_offset = data.find(b'PK\x03\x04')
        if zip_offset == -1:
            logger.error("No embedded zip payload found in py2exe executable")
            return False

        try:
            with zipfile.ZipFile(io.BytesIO(data[zip_offset:]), 'r') as zf:
                count = self._safe_extract_zip(zf, output_dir)
            logger.info(f"Extracted {count} entries from py2exe payload")
            return True
        except Exception as e:
            logger.error(f"py2exe extraction error: {e}")
            return False

    def _extract_pyinstaller(self, target: Path, output_dir: Path) -> bool:
        if not self.extractor_path:
            logger.error("Extractor not available. Please add pyinstxtractor to sources/")
            return False

        output_dir.mkdir(parents=True, exist_ok=True)
        logger.info(f"Extracting {target.name} using pyinstxtractor...")

        try:
            # run pyinstxtractor
            result = subprocess.run(
                [sys.executable, str(self.extractor_path), str(target.resolve())],
                cwd=output_dir,
                capture_output=True,
                text=True,
                timeout=300
            )

            if result.returncode == 0:
                logger.info("Extraction completed successfully")
                logger.debug(result.stdout)
                return True
            else:
                logger.error(f"Extraction failed: {result.stderr}")
                return False

        except subprocess.TimeoutExpired:
            logger.error("Extraction timed out after 5 minutes")
            return False
        except Exception as e:
            logger.error(f"Extraction error: {e}")
            return False

    def extract(self, target: Path, output_dir: Path) -> bool:
        if not target.exists():
            logger.error(f"Target file not found: {target}")
            return False

        # direct zip / library.zip extraction for cx_freeze
        if target.suffix.lower() == '.zip' or target.name.lower() == 'library.zip':
            return self._extract_cx_freeze(target, output_dir)

        try:
            data = target.read_bytes()
        except Exception as e:
            logger.error(f"Failed to read target file: {e}")
            return False

        # pyinstaller detection takes priority over generic zip checks
        is_pyinstaller = b'MEI\x0c\x0b\x0a\x0b\x0e' in data or b'PyInstaller' in data
        if is_pyinstaller:
            return self._extract_pyinstaller(target, output_dir)

        # nuitka compiles to native c/c++ without embedded .pyc bytecode
        if b'Nuitka' in data or b'__nuitka__' in data:
            logger.warning(
                f"{target.name} appears to be compiled with Nuitka. "
                "Nuitka compiles Python to native C/C++ machine code (no .pyc bytecode to extract); "
                "inspect the binary with a native reverse-engineering tool such as Ghidra or IDA."
            )
            return False

        # explicit cx_freeze marker
        cx_zip = self._find_cx_freeze_zip(target)
        if b'cx_Freeze' in data:
            if cx_zip is not None:
                return self._extract_cx_freeze(cx_zip, output_dir)
            logger.error("cx_Freeze executable detected, but sibling library.zip was not found")
            return False

        # explicit py2exe marker
        if b'py2exe' in data:
            return self._extract_py2exe(target, data, output_dir)

        # sibling library.zip heuristic for cx_freeze
        if cx_zip is not None:
            return self._extract_cx_freeze(cx_zip, output_dir)

        # embedded zip payload heuristic for py2exe pe binaries
        is_pe = data[:2] == b'MZ'
        if is_pe and b'PK\x03\x04' in data:
            return self._extract_py2exe(target, data, output_dir)

        # fallback to pyinstaller extractor
        return self._extract_pyinstaller(target, output_dir)


def extract_executable(target: Path, output_dir: Path) -> bool:
    engine = ExtractorEngine()
    return engine.extract(target, output_dir)
