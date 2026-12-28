# Changelog

All notable changes to ZeroPy are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
