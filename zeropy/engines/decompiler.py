"""Decompiler engine wrapper for PyLingual and legacy decompilers"""

from pathlib import Path
from typing import Optional, Literal
import subprocess
import sys
import os
from zeropy.utils.logger import get_logger
from zeropy.utils.file_detector import get_python_version_from_magic


logger = get_logger()

EngineType = Literal['pylingual', 'uncompyle6', 'auto']


class DecompilerEngine:
    """Wrapper for multiple decompiler engines"""

    def __init__(self):
        self.pylingual_path = self._find_pylingual()
        self.uncompyle6_available = self._check_uncompyle6()

    def _find_pylingual(self) -> Optional[Path]:
        """Locate PyLingual in sources directory"""
        sources_dir = Path(__file__).parent.parent.parent / "sources"
        pylingual_path = sources_dir / "pylingual" / "pylingual"

        if pylingual_path.exists():
            return pylingual_path

        logger.warning("PyLingual not found in sources/")
        return None

    def _check_uncompyle6(self) -> bool:
        """Check if uncompyle6 is available"""
        try:
            result = subprocess.run(
                ['uncompyle6', '--version'],
                capture_output=True,
                timeout=5
            )
            return result.returncode == 0
        except Exception:
            return False

    def select_engine(self, bytecode_path: Path, preferred: EngineType = 'auto') -> str:
        """
        Select best decompiler engine based on Python version.

        Args:
            bytecode_path: Path to .pyc file
            preferred: Preferred engine or 'auto'

        Returns:
            Selected engine name
        """
        if preferred != 'auto':
            return preferred

        # Read magic number to detect Python version
        try:
            with open(bytecode_path, 'rb') as f:
                magic = f.read(4)
            py_version = get_python_version_from_magic(magic)

            if py_version and float(py_version) >= 3.10:
                if self.pylingual_path:
                    logger.info(f"Python {py_version} detected, using PyLingual")
                    return 'pylingual'

            if self.uncompyle6_available:
                logger.info(f"Using uncompyle6 for Python {py_version or 'unknown'}")
                return 'uncompyle6'

        except Exception as e:
            logger.warning(f"Could not detect Python version: {e}")

        # Default fallback
        return 'pylingual' if self.pylingual_path else 'uncompyle6'

    def decompile_with_pylingual(self, bytecode: Path, output: Path) -> bool:
        """Decompile using PyLingual"""
        if not self.pylingual_path:
            logger.error("PyLingual not available")
            return False

        logger.info(f"Starting PyLingual decompilation: {bytecode.name}")
        logger.info("This may take 2-5 minutes on first run (downloading models)...")

        try:
            # Используем наш wrapper для PyLingual
            wrapper_path = Path(__file__).parent / "pylingual_wrapper.py"

            # Увеличиваем timeout до 10 минут для первого запуска
            result = subprocess.run(
                [sys.executable, str(wrapper_path), str(bytecode), str(output)],
                capture_output=True,
                text=True,
                timeout=600  # 10 минут
            )

            if result.returncode == 0:
                logger.info("Decompilation completed successfully")
                return True
            else:
                logger.error(f"PyLingual failed: {result.stderr}")
                return False

        except subprocess.TimeoutExpired:
            logger.error("PyLingual timed out after 10 minutes")
            return False
        except Exception as e:
            logger.error(f"PyLingual error: {e}")
            return False

    def decompile_with_uncompyle6(self, bytecode: Path, output: Path) -> bool:
        """Decompile using uncompyle6"""
        if not self.uncompyle6_available:
            logger.error("uncompyle6 not available")
            return False

        logger.info(f"Decompiling with uncompyle6: {bytecode.name}")

        try:
            result = subprocess.run(
                ['uncompyle6', '-o', str(output), str(bytecode)],
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode == 0:
                logger.info("Decompilation successful")
                return True
            else:
                logger.error(f"uncompyle6 failed: {result.stderr}")
                return False

        except Exception as e:
            logger.error(f"uncompyle6 error: {e}")
            return False

    def decompile(self, bytecode: Path, output: Path, engine: EngineType = 'auto') -> bool:
        """
        Decompile bytecode using specified or auto-selected engine.

        Args:
            bytecode: Path to .pyc file
            output: Output .py file path
            engine: Engine to use

        Returns:
            True if successful
        """
        selected_engine = self.select_engine(bytecode, engine)

        output.parent.mkdir(parents=True, exist_ok=True)

        if selected_engine == 'pylingual':
            success = self.decompile_with_pylingual(bytecode, output)
            # Fallback только если engine='auto'
            if not success and engine == 'auto' and self.uncompyle6_available:
                logger.info("Trying fallback to uncompyle6...")
                return self.decompile_with_uncompyle6(bytecode, output)
            return success
        elif selected_engine == 'uncompyle6':
            return self.decompile_with_uncompyle6(bytecode, output)
        else:
            logger.error(f"Unknown engine: {selected_engine}")
            return False


def decompile_bytecode(bytecode: Path, output: Path, engine: EngineType = 'auto') -> bool:
    """
    High-level function to decompile Python bytecode.

    Args:
        bytecode: Path to .pyc file
        output: Output .py file
        engine: Decompiler engine

    Returns:
        True if successful
    """
    decompiler = DecompilerEngine()
    return decompiler.decompile(bytecode, output, engine)
