# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

import importlib.util
import io
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from typing import Optional, Literal
from zeropy.utils.logger import get_logger
from zeropy.utils.file_detector import get_python_version_from_magic


logger = get_logger()

EngineType = Literal['auto', 'pylingual', 'pycdc', 'decompyle3', 'uncompyle6', 'disasm']


class DecompilerEngine:

    def __init__(self):
        self.pylingual_path = self._find_pylingual()
        self.pycdc_path = self._find_pycdc()
        self.decompyle3_cmd = self._find_decompyle3()
        self.decompyle3_available = self.decompyle3_cmd is not None
        self.uncompyle6_cmd = self._find_uncompyle6()
        self.uncompyle6_available = self.uncompyle6_cmd is not None
        self.disasm_available = self._check_disasm()

    def _find_pylingual(self) -> Optional[Path]:
        # locate pylingual in sources directory
        sources_dir = Path(__file__).parent.parent.parent / "sources"
        pylingual_path = sources_dir / "pylingual" / "pylingual"

        if (pylingual_path / "__init__.py").is_file() and (pylingual_path / "decompiler_config.yaml").is_file():
            return pylingual_path

        logger.warning("PyLingual not installed. Run 'zeropy pylingual install' to download it.")
        return None

    def _find_pycdc(self) -> Optional[Path]:
        # locate pycdc binary in path or sources/pycdc
        which_path = shutil.which('pycdc')
        if which_path:
            return Path(which_path)

        bin_dir = Path(sys.executable).parent
        sources_pycdc = Path(__file__).parent.parent.parent / "sources" / "pycdc"
        candidates = [
            bin_dir / "pycdc",
            bin_dir / "pycdc.exe",
            sources_pycdc / "pycdc",
            sources_pycdc / "pycdc.exe",
        ]
        for candidate in candidates:
            if candidate.is_file():
                return candidate

        return None

    def _find_cli_tool(self, tool_name: str) -> Optional[list[str]]:
        # check active python bin dir, global path, and python -m fallback
        bin_dir = Path(sys.executable).parent
        candidates = []

        for name in (tool_name, f"{tool_name}.exe"):
            local_bin = bin_dir / name
            if local_bin.is_file():
                candidates.append([str(local_bin)])

        which_bin = shutil.which(tool_name)
        if which_bin:
            cmd = [which_bin]
            if cmd not in candidates:
                candidates.append(cmd)

        candidates.append([sys.executable, '-m', tool_name])

        for cmd in candidates:
            try:
                result = subprocess.run(
                    cmd + ['--version'],
                    capture_output=True,
                    timeout=5
                )
                if result.returncode == 0:
                    return cmd
            except Exception:
                continue

        return None

    def _find_uncompyle6(self) -> Optional[list[str]]:
        return self._find_cli_tool('uncompyle6')

    def _check_uncompyle6(self) -> bool:
        # keep backward-compatible check method
        self.uncompyle6_cmd = self._find_uncompyle6()
        self.uncompyle6_available = self.uncompyle6_cmd is not None
        return self.uncompyle6_available

    def _find_decompyle3(self) -> Optional[list[str]]:
        return self._find_cli_tool('decompyle3')

    def _check_disasm(self) -> bool:
        # check if xdis is importable for universal disassembly fallback
        return importlib.util.find_spec('xdis') is not None

    def get_available_engines(self) -> dict[str, dict]:
        # return engine availability status for cli/cui displays
        return {
            'pylingual': {
                'available': self.pylingual_path is not None,
                'versions': '3.6 - 3.15',
                'detail': str(self.pylingual_path) if self.pylingual_path else 'not installed',
            },
            'pycdc': {
                'available': self.pycdc_path is not None,
                'versions': '2.0 - 3.14',
                'detail': str(self.pycdc_path) if self.pycdc_path else 'not found in PATH or sources/pycdc',
            },
            'decompyle3': {
                'available': self.decompyle3_available,
                'versions': '3.7 - 3.8',
                'detail': ' '.join(self.decompyle3_cmd) if self.decompyle3_cmd else 'not installed',
            },
            'uncompyle6': {
                'available': self.uncompyle6_available,
                'versions': '1.5 - 3.8',
                'detail': ' '.join(self.uncompyle6_cmd) if self.uncompyle6_cmd else 'not installed',
            },
            'disasm': {
                'available': self.disasm_available,
                'versions': '1.5 - 3.15 (disassembly)',
                'detail': 'xdis built-in' if self.disasm_available else 'xdis not installed',
            },
        }

    def _is_engine_available(self, engine_name: str) -> bool:
        if engine_name == 'pylingual':
            return self.pylingual_path is not None
        if engine_name == 'pycdc':
            return self.pycdc_path is not None
        if engine_name == 'decompyle3':
            return self.decompyle3_available
        if engine_name == 'uncompyle6':
            return self.uncompyle6_available
        if engine_name == 'disasm':
            return self.disasm_available
        return False

    def _parse_version_tuple(self, py_version: Optional[str]) -> Optional[tuple[int, int]]:
        # safely parse version strings like '3.6/3.0', '2.7', '3.14', '3.15'
        if not py_version:
            return None
        try:
            base_version = py_version.split('/')[0].strip()
            parts = base_version.split('.')
            if len(parts) < 2:
                return None
            return (int(parts[0]), int(parts[1]))
        except (ValueError, TypeError):
            return None

    def _detect_bytecode_version(self, bytecode_path: Path) -> tuple[Optional[str], Optional[tuple[int, int]]]:
        try:
            with open(bytecode_path, 'rb') as f:
                magic = f.read(4)
            py_version = get_python_version_from_magic(magic)
            return py_version, self._parse_version_tuple(py_version)
        except Exception as e:
            logger.warning(f"Could not detect Python version: {e}")
            return None, None

    def _get_auto_priority(self, version_tuple: Optional[tuple[int, int]]) -> list[str]:
        # determine fallback chain priority based on python version
        if version_tuple is None:
            return ['pylingual', 'pycdc', 'decompyle3', 'uncompyle6', 'disasm']
        if version_tuple >= (3, 9):
            return ['pylingual', 'pycdc', 'disasm']
        if version_tuple in ((3, 7), (3, 8)):
            return ['decompyle3', 'uncompyle6', 'pycdc', 'pylingual', 'disasm']
        if version_tuple == (3, 6):
            return ['uncompyle6', 'pycdc', 'pylingual', 'disasm']
        return ['uncompyle6', 'pycdc', 'disasm']

    def select_engine(self, bytecode_path: Path, preferred: EngineType = 'auto') -> str:
        if preferred != 'auto':
            return preferred

        py_version, version_tuple = self._detect_bytecode_version(bytecode_path)
        priority = self._get_auto_priority(version_tuple)

        for candidate in priority:
            if self._is_engine_available(candidate):
                logger.info(f"Python {py_version or 'unknown'} detected, selected engine: {candidate}")
                return candidate

        # default fallback if nothing is available
        return priority[0]

    def decompile_with_pylingual(self, bytecode: Path, output: Path) -> bool:
        if not self.pylingual_path:
            logger.error("PyLingual not available")
            return False

        logger.info(f"Starting PyLingual decompilation: {bytecode.name}")
        logger.info("This may take a moment while loading ML models...")

        proc = None
        timer = None
        timed_out = threading.Event()
        recent_lines: list[str] = []

        def _kill_on_timeout():
            timed_out.set()
            if proc is not None and proc.poll() is None:
                try:
                    proc.kill()
                except Exception:
                    pass

        try:
            # use our wrapper for pylingual and stream output live
            wrapper_path = Path(__file__).parent / "pylingual_wrapper.py"
            proc = subprocess.Popen(
                [sys.executable, str(wrapper_path), str(bytecode), str(output)],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )

            # enforce 10-minute timeout cleanly
            timer = threading.Timer(600, _kill_on_timeout)
            timer.daemon = True
            timer.start()

            if proc.stdout is not None:
                for raw_line in proc.stdout:
                    line = raw_line.strip()
                    if not line:
                        continue
                    # skip noisy transformers futurewarning lines
                    if 'FutureWarning' in line:
                        continue
                    logger.info(f"[PyLingual] {line}")
                    recent_lines.append(line)
                    if len(recent_lines) > 10:
                        recent_lines.pop(0)

            returncode = proc.wait()

            if timed_out.is_set():
                logger.error("PyLingual timed out after 10 minutes")
                return False

            if returncode == 0:
                logger.info("Decompilation completed successfully")
                return True

            detail = recent_lines[-1] if recent_lines else f"exit code {returncode}"
            logger.error(f"PyLingual failed: {detail}")
            return False

        except Exception as e:
            logger.error(f"PyLingual error: {e}")
            return False
        finally:
            if timer is not None:
                timer.cancel()
            if proc is not None and proc.stdout is not None:
                try:
                    proc.stdout.close()
                except Exception:
                    pass

    def decompile_with_pycdc(self, bytecode: Path, output: Path) -> bool:
        if not self.pycdc_path:
            logger.error("pycdc not available")
            return False

        logger.info(f"Decompiling with pycdc: {bytecode.name}")

        try:
            result = subprocess.run(
                [str(self.pycdc_path), str(bytecode)],
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode == 0 and result.stdout.strip():
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(result.stdout, encoding='utf-8')
                logger.info("Decompilation successful")
                return True

            err = (result.stderr or result.stdout or f"exit code {result.returncode}").strip()
            logger.error(f"pycdc failed: {err}")
            return False

        except subprocess.TimeoutExpired:
            logger.error("pycdc timed out after 2 minutes")
            return False
        except Exception as e:
            logger.error(f"pycdc error: {e}")
            return False

    def decompile_with_decompyle3(self, bytecode: Path, output: Path) -> bool:
        if not self.decompyle3_available or not self.decompyle3_cmd:
            logger.error("decompyle3 not available")
            return False

        logger.info(f"Decompiling with decompyle3: {bytecode.name}")

        try:
            result = subprocess.run(
                self.decompyle3_cmd + ['-o', str(output), str(bytecode)],
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode == 0 and output.exists() and output.stat().st_size > 0:
                logger.info("Decompilation successful")
                return True

            err = (result.stderr or result.stdout or f"exit code {result.returncode}").strip()
            logger.error(f"decompyle3 failed: {err}")
            return False

        except subprocess.TimeoutExpired:
            logger.error("decompyle3 timed out after 2 minutes")
            return False
        except Exception as e:
            logger.error(f"decompyle3 error: {e}")
            return False

    def decompile_with_uncompyle6(self, bytecode: Path, output: Path) -> bool:
        if not self.uncompyle6_available or not self.uncompyle6_cmd:
            logger.error("uncompyle6 not available")
            return False

        logger.info(f"Decompiling with uncompyle6: {bytecode.name}")

        try:
            result = subprocess.run(
                self.uncompyle6_cmd + ['-o', str(output), str(bytecode)],
                capture_output=True,
                text=True,
                timeout=120
            )

            if result.returncode == 0 and output.exists() and output.stat().st_size > 0:
                logger.info("Decompilation successful")
                return True

            err = (result.stderr or result.stdout or f"exit code {result.returncode}").strip()
            logger.error(f"uncompyle6 failed: {err}")
            return False

        except subprocess.TimeoutExpired:
            logger.error("uncompyle6 timed out after 2 minutes")
            return False
        except Exception as e:
            logger.error(f"uncompyle6 error: {e}")
            return False

    def decompile_with_disasm(self, bytecode: Path, output: Path) -> bool:
        if not self.disasm_available:
            logger.error("xdis not available for disassembly")
            return False

        logger.info(f"Disassembling bytecode with xdis: {bytecode.name}")

        disasm_text = ""

        # try in-process xdis disassembly first
        try:
            from xdis.disasm import disassemble_file

            buffer = io.StringIO()
            disassemble_file(str(bytecode), outstream=buffer)
            disasm_text = buffer.getvalue()
        except Exception as e:
            logger.warning(f"In-process xdis disassembly failed, trying CLI fallback: {e}")

        # fallback to xdis.bin.pydisasm subprocess
        if not disasm_text.strip():
            try:
                result = subprocess.run(
                    [sys.executable, '-m', 'xdis.bin.pydisasm', str(bytecode)],
                    capture_output=True,
                    text=True,
                    timeout=120
                )
                if result.returncode == 0 and result.stdout.strip():
                    disasm_text = result.stdout
                else:
                    err = (result.stderr or result.stdout or f"exit code {result.returncode}").strip()
                    logger.error(f"xdis disassembly failed: {err}")
                    return False
            except Exception as e:
                logger.error(f"xdis disassembly error: {e}")
                return False

        if not disasm_text.strip():
            logger.error("xdis produced empty disassembly")
            return False

        output.parent.mkdir(parents=True, exist_ok=True)
        header = "# Disassembled with xdis (fallback)\n"
        output.write_text(header + disasm_text, encoding='utf-8')
        logger.info("Disassembly completed successfully")
        return True

    def _run_engine(self, engine_name: str, bytecode: Path, output: Path) -> bool:
        if engine_name == 'pylingual':
            return self.decompile_with_pylingual(bytecode, output)
        if engine_name == 'pycdc':
            return self.decompile_with_pycdc(bytecode, output)
        if engine_name == 'decompyle3':
            return self.decompile_with_decompyle3(bytecode, output)
        if engine_name == 'uncompyle6':
            return self.decompile_with_uncompyle6(bytecode, output)
        if engine_name == 'disasm':
            return self.decompile_with_disasm(bytecode, output)

        logger.error(f"Unknown engine: {engine_name}")
        return False

    def decompile(self, bytecode: Path, output: Path, engine: EngineType = 'auto') -> bool:
        output.parent.mkdir(parents=True, exist_ok=True)

        if engine != 'auto':
            return self._run_engine(engine, bytecode, output)

        # auto mode: try available engines in version-specific priority order
        py_version, version_tuple = self._detect_bytecode_version(bytecode)
        priority = self._get_auto_priority(version_tuple)
        available_chain = [name for name in priority if self._is_engine_available(name)]

        if not available_chain:
            logger.error("No decompiler engines are available")
            return False

        logger.info(
            f"Python {py_version or 'unknown'} detected; auto engine order: {', '.join(available_chain)}"
        )

        for idx, candidate in enumerate(available_chain):
            if idx > 0:
                logger.info(f"Falling back to {candidate}...")
            if self._run_engine(candidate, bytecode, output):
                return True

        return False


def decompile_bytecode(bytecode: Path, output: Path, engine: EngineType = 'auto') -> bool:
    decompiler = DecompilerEngine()
    return decompiler.decompile(bytecode, output, engine)
