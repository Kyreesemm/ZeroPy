# Changelog

All notable changes to ZeroPy are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.4] - 2026-12-29

### Added
- **Multi-engine decompiler support** (`zeropy/engines/decompiler.py`, `zeropy/cli/main.py`): added `pycdc` (C++ Decompyle++, optional binary), `decompyle3` (Python 3.7–3.8, optional package), and `disasm` (universal `xdis` bytecode disassembly fallback for Python 1.5–3.15), with version-aware `auto` fallback chain and `zeropy engines` status command.
- **Additional extractors & detectors** (`zeropy/engines/extractor.py`, `zeropy/utils/file_detector.py`): added `cx_Freeze` (`library.zip`) and `py2exe` (embedded PE zip) extraction, informative `Nuitka` native-binary detection, Python 1.5–2.7 magic numbers, `PyArmor` obfuscation detection, and `Cython` detection for `.pyd` files.
- **Live PyLingual logging** (`zeropy/engines/decompiler.py`, `zeropy/engines/pylingual_wrapper.py`): streamed PyLingual wrapper and internal `pylingual` logger output live via `Popen` (`[PyLingual] ...`) during decompilation; removed deprecated `TRANSFORMERS_CACHE` env var warning.
- **Dedicated Updates & Settings CUI screens** (`zeropy/cui/updates_ui.py`, `zeropy/cui/settings_ui.py`, `zeropy/cui/menu.py`): moved PyLingual install/update out of Model Manager into Main Menu item `8` (`Updates`, with engine/tool availability table), added `9` (`Settings`, persisted to `~/.config/zeropy/config.json` with General & Auto-RE sections), and added planned placeholders `6` (`Deobfuscation`) and `7` (`LLM Assistant`).
- **Upstream PyLingual installer & updater** (`zeropy/engines/pylingual_installer.py`): downloads pinned `syssec-utd/pylingual` (`v0.1.0`, commit `11a1516d84a6c2aa71ec23fbd11e4b99dc8c4a86`) directly from GitHub, safely extracts only runtime files (`pylingual/` and `LICENSE`) while discarding extras (`demo.gif`, `dev_scripts/`, `tests/`, `uv.lock`, etc.), validates against path traversal, performs atomic backup/swap installation, and records `.zeropy_install.json` metadata.
- **PyLingual CLI management**: added `zeropy pylingual status|install|update` commands (`zeropy/cli/main.py`).
- **Python 3.14 & 3.15 support**: upgraded PyLingual config to `v0.1.0` (models for Python 3.6–3.15, including `py313 v3`, `py314 v11`, `py315 v7`) and updated `zeropy/utils/file_detector.py` with accurate magic numbers and pre-release ranges for Python 3.13–3.15.
- **Shared/LoRA model architecture groundwork** (`zeropy/engines/model_manager.py`, `zeropy/engines/pylingual_wrapper.py`): added support for parsing both `per_version` configs and upcoming `universal-model` (`shared` backbone + optional `ADAPTER`/`LORA` entries), safe shared-tokenizer deletion, and `load_models()` signature detection.
- **Automated unit tests** (`tests/`): added unit tests for `PyLingualInstaller`, `PyLingualModelManager`, `file_detector`, `DecompilerEngine`, `ExtractorEngine`, `settings_ui`, and `Analyze File` table alignment.
- **Declared `redis` dependency** in `pyproject.toml` and `requirements.txt` (required by upstream PyLingual `v0.1.0`).

### Changed
- **CUI layout & compactness** (`zeropy/cui/menu.py`, `zeropy/cui/models_ui.py`, `zeropy/cui/updates_ui.py`, `zeropy/cui/settings_ui.py`): switched `Analyze File` to a single unified table aligned to the longest property label, arranged Main Menu in two columns (5 items per column), and tightened double blank-line gaps to single blank lines across CUI screens.
- Removed vendored `sources/pylingual/` from git tracking and added it to `.gitignore`.
- Updated `zeropy/engines/pylingual_wrapper.py` for PyLingual `v0.1.0`: removed obsolete NetworkX 3.6 `CFG` monkey-patches, kept a minimal `xdis 6.1.x` compatibility shim (preserving `uncompyle6` compatibility), added local `pythonX.Y` compilation fallback when `uv`/`uvx` is absent, and checked exact repo IDs from `decompiler_config.yaml`.
- Updated `zeropy/engines/decompiler.py` to verify both `__init__.py` and `decompiler_config.yaml` and print install instructions when PyLingual is missing.
- Updated `README.md` and `docs/README-ru.md` for `v0.1.4` with development warning, experimental run instructions, and expanded credits.

### Fixed
- **Double-counted model sizes** (`zeropy/engines/model_manager.py`): deduplicated files by `(st_dev, st_ino)` so HuggingFace `snapshots/` symlinks and `blobs/` are no longer counted twice (`2538.0 MB` instead of `5076.0 MB`).
- **Python 3.13 & 3.14 magic number detection** (`zeropy/utils/file_detector.py`): fixed `3.13` (`3571` / `0x0DF3`) and `3.14` (`3627` / `0x0E2B`) magic numbers and added `3.15` (`3666` / `0x0E52`).

## [0.1.3] - 2026-12-29

### Fixed
- **Model downloader live progress bars** (`zeropy/engines/model_manager.py`): stopped redirecting `sys.stdout`/`sys.stderr` to `StringIO` during `snapshot_download()`, which previously froze `rich.progress.Progress` at `0%` until completion. Progress bars now update dynamically with real downloaded/total MB, speed, and ETA.
- **Model download repo size calculation** (`zeropy/engines/model_manager.py`): replaced hardcoded `800 MB` / `50 MB` estimates with actual repository metadata sizes via `HfApi().model_info(..., files_metadata=True)`, with graceful fallback to downloaded MB display when unavailable.
- **Model download status reporting** (`zeropy/cli/main.py`, `zeropy/cui/models_ui.py`): tracked succeeded/failed counts instead of always reporting `Download complete` even when downloads failed.
- **Version mismatch**: updated `zeropy/__init__.py` to `0.1.3` and switched CLI (`zeropy/cli/main.py`) and CUI banner (`zeropy/cui/menu.py`) to read `__version__` from a single source of truth.
- **Missing declared dependencies**: added `pyyaml>=6.0` and `huggingface-hub` to `pyproject.toml` and `requirements.txt`.
- **PyLingual wrapper bugs** (`zeropy/engines/pylingual_wrapper.py`):
  - Imported missing `load_module_from_file_object` from `xdis.load`.
  - Checked cached model snapshots specifically for the detected Python version instead of globbing all cached `models--*` directories.
  - Respected user-supplied `HF_HUB_OFFLINE` environment variable (defaulting to `'1'`) and printed an actionable error when the required model is not cached locally.
- **Engine selection crash on ambiguous magic number** (`zeropy/engines/decompiler.py`): parsed Python version safely when `get_python_version_from_magic()` returns `'3.6/3.0'` instead of calling `float()` directly; updated misleading PyLingual startup log message.
- **Auto-RE filename collisions** (`zeropy/core/auto_re.py`): preserved relative subdirectory structure under `decompiled/` when decompiling extracted bytecode files instead of flattening all outputs into one directory.
- **Relative path extraction failure** (`zeropy/engines/extractor.py`): resolved `target` to an absolute path before passing it to `pyinstxtractor` with `cwd=output_dir` (previously failed on relative CLI paths like `trains/timer.exe`).
- **False-success CLI output** (`zeropy/cli/main.py`): checked return values of `extract_executable()` and `decompile_bytecode()` so failed runs print an error and exit non-zero instead of printing `✓`.
- **Decompile output prompt/help wording** (`zeropy/cli/main.py`, `zeropy/cui/menu.py`): clarified `Output file` / `Output file path` instead of `Output directory` when decompiling a single `.pyc` file.
- **Remaining Russian comments & typo**: translated leftover Russian comments in `zeropy/engines/model_manager.py` and `zeropy/cui/models_ui.py`, and fixed typo `текушая` → `текущая` in `docs/README-ru.md`.

### Changed
- Consolidated duplicated model/tokenizer download monitoring logic in `zeropy/engines/model_manager.py` into a shared `download_with_monitor()` helper.
- Replaced global `tqdm` monkey-patching with `tqdm_class=SilentTqdm` passed directly to `snapshot_download()`.

## [0.1.2] - 2026-05-06

### Added
- Initial public repository setup with CLI (`auto`, `extract`, `decompile`, `cui`, `models`), CUI interface, PyLingual model manager, extended file detector (`PE`, `ELF`, `.pyc`, `.pyd`, `.py`), and vendored `pyinstxtractor`, `pyinstxtractor-ng`, and `pylingual` engines.
- GPL-3.0 license headers and standardized code comments across `zeropy/`.
- Fixed `all_models` definition bug in `PyLingualModelManager.get_models_by_python_version()`.
