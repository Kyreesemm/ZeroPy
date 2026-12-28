# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

import os
import yaml
from pathlib import Path
from typing import Optional, List, Dict, Tuple
from dataclasses import dataclass
from enum import Enum

from zeropy.utils.logger import get_logger

logger = get_logger()


class ModelStatus(Enum):
    NOT_DOWNLOADED = "not_downloaded"
    DOWNLOADING = "downloading"
    DOWNLOADED = "downloaded"
    CORRUPTED = "corrupted"


@dataclass
class ModelInfo:
    python_version: str  # e.g., "3.10"
    model_type: str  # "segmenter" or "statement"
    repo_id: str  # HuggingFace repo ID
    revision: str  # Git revision/branch
    tokenizer_repo: Optional[str] = None  # for segmenter models
    local_path: Optional[Path] = None
    status: ModelStatus = ModelStatus.NOT_DOWNLOADED
    size_mb: Optional[float] = None

    @property
    def display_name(self) -> str:
        return f"Python {self.python_version} - {self.model_type.title()}"

    @property
    def version_key(self) -> str:
        return f"v{self.python_version}"


class PyLingualModelManager:

    def __init__(self, models_dir: Optional[Path] = None):
        if models_dir is None:
            # default to models/ in project root
            self.models_dir = Path(__file__).parent.parent.parent / "models"
        else:
            self.models_dir = Path(models_dir)

        self.models_dir.mkdir(parents=True, exist_ok=True)

        # path to PyLingual config
        self.config_path = Path(__file__).parent.parent.parent / "sources" / "pylingual" / "pylingual" / "decompiler_config.yaml"

        self._models_cache: Optional[List[ModelInfo]] = None

    def _load_config(self) -> Dict:
        if not self.config_path.exists():
            logger.error(f"PyLingual config not found: {self.config_path}")
            return {}

        with open(self.config_path, 'r') as f:
            return yaml.safe_load(f)

    def get_available_models(self) -> List[ModelInfo]:
        if self._models_cache is not None:
            return self._models_cache

        config = self._load_config()
        models = []

        for version_key, version_config in config.items():
            # Extract Python version (e.g., "v3.10" -> "3.10")
            py_version = version_key.replace('v', '')

            # Segmentation model
            seg_config = version_config.get('SEGMENTATION_MODEL', {})
            if seg_config:
                seg_model = ModelInfo(
                    python_version=py_version,
                    model_type="segmenter",
                    repo_id=seg_config.get('REPO', ''),
                    revision=seg_config.get('REVISION', 'main'),
                    tokenizer_repo=seg_config.get('TOKENIZER'),
                    local_path=self._get_model_path(py_version, 'segmenter'),
                    status=self._check_model_status(py_version, 'segmenter')
                )
                models.append(seg_model)

            # statement model
            stmt_config = version_config.get('STATEMENT_MODEL', {})
            if stmt_config:
                stmt_model = ModelInfo(
                    python_version=py_version,
                    model_type="statement",
                    repo_id=stmt_config.get('REPO', ''),
                    revision=stmt_config.get('REVISION', 'main'),
                    tokenizer_repo=stmt_config.get('TOKENIZER'),
                    local_path=self._get_model_path(py_version, 'statement'),
                    status=self._check_model_status(py_version, 'statement')
                )
                models.append(stmt_model)

        self._models_cache = models
        return models

    def get_models_by_python_version(self, version: str) -> List[ModelInfo]:
        all_models = self.get_available_models()
        return [m for m in all_models if m.python_version == version]

    def get_downloaded_models(self) -> List[ModelInfo]:
        all_models = self.get_available_models()
        return [m for m in all_models if m.status == ModelStatus.DOWNLOADED]

    def get_not_downloaded_models(self) -> List[ModelInfo]:
        all_models = self.get_available_models()
        return [m for m in all_models if m.status == ModelStatus.NOT_DOWNLOADED]

    def _get_model_path(self, py_version: str, model_type: str) -> Path:
        return self.models_dir / f"py{py_version.replace('.', '')}" / model_type

    def _check_model_status(self, py_version: str, model_type: str) -> ModelStatus:
        # get repo_id for model
        config = self._load_config()
        version_key = f"v{py_version}"

        if version_key not in config:
            return ModelStatus.NOT_DOWNLOADED

        version_config = config[version_key]

        if model_type == "segmenter":
            repo_id = version_config.get('SEGMENTATION_MODEL', {}).get('REPO', '')
        else:
            repo_id = version_config.get('STATEMENT_MODEL', {}).get('REPO', '')

        if not repo_id:
            return ModelStatus.NOT_DOWNLOADED

        hf_cache_name = f"models--{repo_id.replace('/', '--')}"
        model_cache_path = self.models_dir / hf_cache_name

        if not model_cache_path.exists():
            return ModelStatus.NOT_DOWNLOADED

        # check for snapshots (HuggingFace structure)
        snapshots_dir = model_cache_path / "snapshots"
        if snapshots_dir.exists() and any(snapshots_dir.iterdir()):
            return ModelStatus.DOWNLOADED

        return ModelStatus.NOT_DOWNLOADED

    def _get_repo_size_bytes(self, repo_id: str, revision: Optional[str] = None) -> Optional[int]:
        try:
            from huggingface_hub import HfApi

            info = HfApi().model_info(
                repo_id=repo_id,
                revision=revision or "main",
                files_metadata=True,
            )
            total = sum((getattr(s, "size", None) or 0) for s in (info.siblings or []))
            return total if total > 0 else None
        except Exception:
            return None

    @staticmethod
    def _format_bytes_mb(num_bytes: int) -> str:
        return f"{num_bytes / (1024 * 1024):.1f} MB"

    @staticmethod
    def _format_eta(seconds: int) -> str:
        if seconds < 0:
            return "..."
        if seconds >= 60:
            return f"{seconds // 60}m {seconds % 60}s"
        return f"{seconds}s"

    def _get_dir_size_bytes(self, path: Path) -> int:
        if not path.exists():
            return 0
        total = 0
        for f in path.rglob('*'):
            try:
                if f.is_file():
                    total += f.stat().st_size
            except OSError:
                continue
        return total

    def download_model(self, model: ModelInfo, progress_callback=None) -> bool:
        try:
            import logging
            import warnings
            import threading
            import time

            for logger_name in (
                "huggingface_hub",
                "transformers",
                "filelock",
                "urllib3",
                "requests",
                "tqdm",
            ):
                lib_logger = logging.getLogger(logger_name)
                lib_logger.setLevel(logging.CRITICAL)
                lib_logger.disabled = True

            warnings.filterwarnings('ignore')

            os.environ['HF_HUB_DISABLE_PROGRESS_BARS'] = '1'
            os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
            os.environ['HF_HUB_DISABLE_IMPLICIT_TOKEN'] = '1'
            os.environ['HF_HUB_VERBOSITY'] = 'error'
            os.environ['TQDM_DISABLE'] = '1'

            from threading import RLock

            class SilentTqdm:
                _lock = RLock()

                def __init__(self, *args, **kwargs):
                    self.n = 0
                    self.total = kwargs.get('total', 0)
                    self.disable = True

                def __enter__(self):
                    return self

                def __exit__(self, *args):
                    pass

                def update(self, *args, **kwargs):
                    pass

                def close(self):
                    pass

                def set_description(self, *args, **kwargs):
                    pass

                def set_postfix(self, *args, **kwargs):
                    pass

                @classmethod
                def get_lock(cls):
                    return cls._lock

                @classmethod
                def set_lock(cls, lock):
                    cls._lock = lock

                def __iter__(self):
                    return iter([])

                def __len__(self):
                    return 0

            from huggingface_hub import snapshot_download

            if progress_callback:
                progress_callback(0, 100, f"Preparing {model.display_name}...")

            # query real repo sizes before downloading
            model_total = self._get_repo_size_bytes(model.repo_id, model.revision)
            tok_total = self._get_repo_size_bytes(model.tokenizer_repo) if model.tokenizer_repo else 0

            def download_with_monitor(
                repo_id: str,
                revision: Optional[str],
                label: str,
                cache_path: Path,
                total_bytes: Optional[int],
                pct_start: int,
                pct_span: int,
            ):
                stop_event = threading.Event()
                start_time = time.time()

                def monitor():
                    last_size = self._get_dir_size_bytes(cache_path)
                    last_time = start_time
                    speeds = []

                    while not stop_event.is_set():
                        current_size = self._get_dir_size_bytes(cache_path)
                        now = time.time()
                        dt = now - last_time

                        if current_size > last_size and dt > 0:
                            speed_mb = (current_size - last_size) / dt / (1024 * 1024)
                            speeds.append(speed_mb)
                            if len(speeds) > 5:
                                speeds.pop(0)
                            last_size = current_size
                            last_time = now

                        avg_speed = sum(speeds) / len(speeds) if speeds else 0.0
                        downloaded_str = self._format_bytes_mb(current_size)

                        if total_bytes and total_bytes > 0:
                            ratio = min(current_size / total_bytes, 1.0)
                            pct = pct_start + int(ratio * pct_span)
                            total_str = self._format_bytes_mb(total_bytes)
                            if avg_speed > 0:
                                rem_bytes = max(total_bytes - current_size, 0)
                                eta_str = self._format_eta(int(rem_bytes / (avg_speed * 1024 * 1024)))
                                desc = f"{label} ({downloaded_str}/{total_str}, {avg_speed:.1f} MB/s, ETA: {eta_str})"
                            else:
                                desc = f"{label} ({downloaded_str}/{total_str})"
                        else:
                            pct = pct_start
                            if avg_speed > 0:
                                desc = f"{label} ({downloaded_str}, {avg_speed:.1f} MB/s)"
                            else:
                                desc = f"{label} ({downloaded_str})"

                        if progress_callback:
                            progress_callback(min(pct, 99), 100, desc)

                        stop_event.wait(0.3)

                monitor_thread = threading.Thread(target=monitor, daemon=True)
                monitor_thread.start()
                try:
                    kwargs = {
                        "repo_id": repo_id,
                        "cache_dir": str(self.models_dir),
                        "max_workers": 4,  # parallel download
                        "tqdm_class": SilentTqdm,
                    }
                    if revision:
                        kwargs["revision"] = revision
                    snapshot_download(**kwargs)
                finally:
                    stop_event.set()
                    monitor_thread.join(timeout=1)

            model_cache_path = self.models_dir / f"models--{model.repo_id.replace('/', '--')}"
            model_span = 85 if model.tokenizer_repo else 100

            download_with_monitor(
                repo_id=model.repo_id,
                revision=model.revision,
                label=model.display_name,
                cache_path=model_cache_path,
                total_bytes=model_total,
                pct_start=0,
                pct_span=model_span,
            )

            if model.tokenizer_repo:
                tokenizer_cache_path = self.models_dir / f"models--{model.tokenizer_repo.replace('/', '--')}"
                download_with_monitor(
                    repo_id=model.tokenizer_repo,
                    revision=None,
                    label=f"{model.display_name} (tokenizer)",
                    cache_path=tokenizer_cache_path,
                    total_bytes=tok_total,
                    pct_start=85,
                    pct_span=15,
                )

            if progress_callback:
                progress_callback(100, 100, f"{model.display_name} downloaded")

            # update status
            model.status = ModelStatus.DOWNLOADED
            self._invalidate_cache()

            return True

        except Exception as e:
            if progress_callback:
                progress_callback(0, 100, f"Failed: {str(e)}")
            return False

    def delete_model(self, model: ModelInfo) -> bool:
        
        try:
            if model.status != ModelStatus.DOWNLOADED:
                logger.warning(f"Model {model.display_name} is not downloaded")
                return False

            import shutil

            # remove model from HuggingFace cache
            hf_cache_name = f"models--{model.repo_id.replace('/', '--')}"
            model_cache_path = self.models_dir / hf_cache_name

            if model_cache_path.exists():
                shutil.rmtree(model_cache_path)

            # remove tokenizer if exists
            if model.tokenizer_repo:
                tokenizer_cache_name = f"models--{model.tokenizer_repo.replace('/', '--')}"
                tokenizer_cache_path = self.models_dir / tokenizer_cache_name
                if tokenizer_cache_path.exists():
                    shutil.rmtree(tokenizer_cache_path)

            # update status
            model.status = ModelStatus.NOT_DOWNLOADED
            self._invalidate_cache()

            return True

        except Exception as e:
            logger.error(f"Failed to delete {model.display_name}: {e}")
            return False

    def get_model_size(self, model: ModelInfo) -> Optional[float]:
        
        if model.status != ModelStatus.DOWNLOADED:
            return None

        try:
            total_size = 0

            # model size
            hf_cache_name = f"models--{model.repo_id.replace('/', '--')}"
            model_cache_path = self.models_dir / hf_cache_name

            if model_cache_path.exists():
                for path in model_cache_path.rglob('*'):
                    if path.is_file():
                        total_size += path.stat().st_size

            # tokenizer size
            if model.tokenizer_repo:
                tokenizer_cache_name = f"models--{model.tokenizer_repo.replace('/', '--')}"
                tokenizer_cache_path = self.models_dir / tokenizer_cache_name
                if tokenizer_cache_path.exists():
                    for path in tokenizer_cache_path.rglob('*'):
                        if path.is_file():
                            total_size += path.stat().st_size

            return total_size / (1024 * 1024)  # Convert to MB

        except Exception as e:
            logger.error(f"Failed to calculate size for {model.display_name}: {e}")
            return None

    def get_total_size(self) -> float:
        total = 0.0
        for model in self.get_downloaded_models():
            size = self.get_model_size(model)
            if size:
                total += size
        return total

    def setup_environment_for_local_models(self):
        
        os.environ['HF_HOME'] = str(self.models_dir)
        os.environ['TRANSFORMERS_CACHE'] = str(self.models_dir)
        os.environ['HF_HUB_CACHE'] = str(self.models_dir)
        logger.info(f"Set HuggingFace cache to: {self.models_dir}")

    def _invalidate_cache(self):
        self._models_cache = None

    def get_summary(self) -> Dict:
        
        all_models = self.get_available_models()
        downloaded = self.get_downloaded_models()

        # group by python version
        versions = {}
        for model in all_models:
            if model.python_version not in versions:
                versions[model.python_version] = {
                    'total': 0,
                    'downloaded': 0
                }
            versions[model.python_version]['total'] += 1
            if model.status == ModelStatus.DOWNLOADED:
                versions[model.python_version]['downloaded'] += 1

        return {
            'total_models': len(all_models),
            'downloaded_models': len(downloaded),
            'total_size_mb': self.get_total_size(),
            'models_dir': str(self.models_dir),
            'versions': versions
        }


def get_model_manager() -> PyLingualModelManager:
    return PyLingualModelManager()
