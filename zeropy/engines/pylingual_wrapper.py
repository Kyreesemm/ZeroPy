# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

import inspect
import logging
import os
import sys
from pathlib import Path

# critical: set environment variables before any imports
MODELS_DIR = Path(__file__).parent.parent.parent / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

os.environ['HF_HOME'] = str(MODELS_DIR)
os.environ['HF_HUB_CACHE'] = str(MODELS_DIR)
os.environ['TORCH_HOME'] = str(MODELS_DIR)
os.environ['HF_DATASETS_CACHE'] = str(MODELS_DIR)
os.environ['HUGGINGFACE_HUB_CACHE'] = str(MODELS_DIR)
os.environ['XDG_CACHE_HOME'] = str(MODELS_DIR)

os.environ['HF_HUB_DISABLE_PROGRESS_BARS'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
os.environ.setdefault('HF_HUB_OFFLINE', '1')

# add PyLingual to path AFTER setting environment variables
PYLINGUAL_PATH = Path(__file__).parent.parent.parent / "sources" / "pylingual"
if PYLINGUAL_PATH.exists():
    sys.path.insert(0, str(PYLINGUAL_PATH))


def _repo_has_snapshot(repo_id: str) -> bool:
    if not repo_id:
        return False
    cache_dir = MODELS_DIR / f"models--{repo_id.replace('/', '--')}" / "snapshots"
    return cache_dir.exists() and any(cache_dir.iterdir())


def _get_required_repos(config_path: Path, py_version) -> tuple[str, list[str]]:
    import yaml

    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}

    # universal/shared architecture (no v3.x version keys)
    if (
        "SEGMENTATION_MODEL" in config
        and "STATEMENT_MODEL" in config
        and not any(isinstance(k, str) and k.startswith("v") for k in config.keys())
    ):
        repos = []
        for section in ("SEGMENTATION_MODEL", "STATEMENT_MODEL"):
            repo = config.get(section, {}).get("REPO")
            if repo:
                repos.append(repo)
        return "shared", repos

    version_key = f"v{py_version[0]}.{py_version[1]}"
    if version_key not in config:
        return "unsupported", []

    version_cfg = config[version_key]
    repos = []
    for section in ("SEGMENTATION_MODEL", "STATEMENT_MODEL"):
        model_cfg = version_cfg.get(section, {})
        repo = model_cfg.get("REPO")
        if repo:
            repos.append(repo)
        adapter = model_cfg.get("ADAPTER") or model_cfg.get("LORA")
        if isinstance(adapter, dict) and adapter.get("REPO"):
            repos.append(adapter["REPO"])
    return "per_version", repos


def _patch_pycfile_for_older_xdis(PYCFile):
    """Handle xdis 6.1.x 7-tuple load_module output alongside 8-tuple xdis 6.3+."""
    import pathlib
    from io import BytesIO
    import xdis.opcodes
    from xdis.load import load_module, load_module_from_file_object
    from pylingual.editable_bytecode import EditableBytecode
    from pylingual.utils.version import PythonVersion

    def compat_init(self, source, name_prefix=None, reference=None, previous=None):
        self.pyc_path = None
        self.source = source

        if isinstance(source, bytes):
            result = load_module_from_file_object(BytesIO(source))
        elif isinstance(source, pathlib.Path):
            result = load_module(str(source))
            self.pyc_path = source
        elif isinstance(source, str):
            result = load_module(source)
            self.pyc_path = pathlib.Path(source)
        elif source is not None:
            result = load_module(source)
        else:
            result = (None, None, None, None, None, None, None, None)

        if len(result) < 7:
            raise ValueError(f"Unexpected xdis load_module result length: {len(result)}")

        version, self.timestamp, self.magic, self.code, self.ispypy, self.source_size, self.sip_hash = result[:7]
        self.file_offsets = result[7] if len(result) >= 8 else None

        self.version = PythonVersion(version)
        opcode = getattr(xdis.opcodes, f"opcode_{self.version[0]}{self.version[1]}")

        init_params = inspect.signature(EditableBytecode.__init__).parameters
        kwargs = {"name_prefix": name_prefix}
        if "reference" in init_params:
            kwargs["reference"] = reference
        if "previous" in init_params:
            kwargs["previous"] = previous

        EditableBytecode.__init__(self, self.code, opcode, self.version, **kwargs)

    PYCFile.__init__ = compat_init


def _patch_compile_version():
    """Use local pythonX.Y when available; fall back gracefully when uv/uvx is absent."""
    import shutil
    import subprocess
    import pylingual.decompiler as pylingual_decompiler
    from pylingual.utils import generate_bytecode

    orig_compile_version = generate_bytecode.compile_version

    def compat_compile_version(py_file, out_file, version):
        py_file = str(py_file)
        out_file = str(out_file)
        ver = generate_bytecode.PythonVersion(version)

        if ver == sys.version_info:
            return generate_bytecode._compile_native(py_file=py_file, out_file=out_file)

        local_python = shutil.which(f"python{ver.as_str()}")
        if local_python:
            compile_cmd = (
                f"import py_compile, sys; "
                f"assert sys.version_info[:2] == {ver.as_tuple()!r}; "
                f"py_compile.compile({py_file!r}, cfile={out_file!r}, doraise=True, optimize=0)"
            )
            proc = subprocess.run(
                [local_python, "-c", compile_cmd],
                shell=False,
                capture_output=True,
                text=True,
                env={**os.environ, "PYTHONWARNINGS": "ignore"},
            )
            if proc.returncode != 0:
                raise generate_bytecode.CompileError(proc.stderr or proc.stdout or "Compilation failed")
            return

        if ver in generate_bytecode.UV_VERSIONS:
            if not shutil.which("uvx") and not shutil.which("uv"):
                raise generate_bytecode.PyenvError(
                    f"Skipping equivalence check for Python {ver.as_str()}: neither python{ver.as_str()} nor uv/uvx is installed."
                )

        return orig_compile_version(py_file, out_file, ver)

    generate_bytecode.compile_version = compat_compile_version
    pylingual_decompiler.compile_version = compat_compile_version


def _configure_pylingual_logging() -> None:
    # stream pylingual internal progress logs directly to stderr
    pylingual_logger = logging.getLogger("pylingual")
    pylingual_logger.setLevel(logging.INFO)
    pylingual_logger.propagate = False
    if not pylingual_logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setLevel(logging.INFO)
        handler.setFormatter(logging.Formatter("%(message)s"))
        pylingual_logger.addHandler(handler)


def decompile_file(pyc_path: Path, output_path: Path) -> bool:
    if not (PYLINGUAL_PATH / "pylingual" / "__init__.py").is_file():
        print(
            "✗ PyLingual is not installed. Run 'zeropy pylingual install' first (or use Model Manager in CUI).",
            file=sys.stderr,
            flush=True,
        )
        return False

    try:
        _configure_pylingual_logging()
        print("[1/5] Loading PyLingual modules...", file=sys.stderr, flush=True)

        from pylingual.decompiler import Decompiler
        from pylingual.editable_bytecode import PYCFile
        from pylingual.models import load_models

        print("[2/5] Loading .pyc file...", file=sys.stderr, flush=True)

        # keep compatibility with xdis 6.1.x (required by uncompyle6) as well as xdis 6.3+
        _patch_pycfile_for_older_xdis(PYCFile)
        _patch_compile_version()

        pyc = PYCFile(str(pyc_path))
        version_str = f"{pyc.version[0]}.{pyc.version[1]}"
        print(f"    Detected Python version: {pyc.version}", file=sys.stderr, flush=True)

        print("[3/5] Loading ML models from local cache...", file=sys.stderr, flush=True)
        print(f"    Models directory: {MODELS_DIR}", file=sys.stderr, flush=True)

        config_path = PYLINGUAL_PATH / "pylingual" / "decompiler_config.yaml"
        arch, required_repos = _get_required_repos(config_path, pyc.version)

        if arch == "unsupported":
            print(
                f"    ERROR: Python {version_str} is not listed in {config_path.name}.",
                file=sys.stderr,
                flush=True,
            )
            return False

        missing_repos = [repo for repo in required_repos if not _repo_has_snapshot(repo)]
        if missing_repos:
            if os.environ.get('HF_HUB_OFFLINE') == '1':
                print(
                    f"    ERROR: Missing cached models for Python {version_str}: {', '.join(missing_repos)}. "
                    f"Run 'zeropy models download {version_str if arch == 'per_version' else 'shared'}' first (or use Model Manager in CUI).",
                    file=sys.stderr,
                    flush=True,
                )
                return False
            print(
                f"    WARNING: Missing cached models for Python {version_str}; attempting download.",
                file=sys.stderr,
                flush=True,
            )
        else:
            print(
                f"    Found cached {arch} model(s) for Python {version_str}",
                file=sys.stderr,
                flush=True,
            )

        # support both per-version load_models(config_file, version=...) and universal load_models(config_file)
        load_params = inspect.signature(load_models).parameters
        if "version" in load_params and arch != "shared":
            segmenter, translator = load_models(config_file=config_path, version=pyc.version)
        else:
            segmenter, translator = load_models(config_file=config_path)

        print("    Models loaded successfully", file=sys.stderr, flush=True)

        print("[4/5] Decompiling bytecode...", file=sys.stderr, flush=True)

        decompiler = Decompiler(
            pyc=pyc,
            segmenter=segmenter,
            translator=translator,
            version=pyc.version,
            top_k=5,
            trust_lnotab=True,
        )
        result = decompiler()

        print("[5/5] Saving result...", file=sys.stderr, flush=True)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(result.decompiled_source)

        print("✓ Decompilation complete!", file=sys.stderr, flush=True)
        return True

    except Exception as e:
        import traceback
        print(f"\n✗ PyLingual wrapper error: {e}", file=sys.stderr)
        traceback.print_exc(file=sys.stderr)
        return False


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python pylingual_wrapper.py <input.pyc> <output.py>")
        sys.exit(1)

    input_file = Path(sys.argv[1])
    output_file = Path(sys.argv[2])

    success = decompile_file(input_file, output_file)
    sys.exit(0 if success else 1)
