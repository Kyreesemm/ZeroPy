# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

from pathlib import Path
from typing import Optional
import subprocess
import sys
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

    def extract(self, target: Path, output_dir: Path) -> bool:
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


def extract_executable(target: Path, output_dir: Path) -> bool:
    engine = ExtractorEngine()
    return engine.extract(target, output_dir)
