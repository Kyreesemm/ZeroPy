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

    def download_model(self, model: ModelInfo, progress_callback=None) -> bool:
        
        try:
            # lazy import to avoid loading heavy dependencies
            import logging
            import warnings
            import os
            import threading
            import time
            import sys
            from io import StringIO

            # completely disable all logs and warnings
            logging.getLogger("huggingface_hub").setLevel(logging.CRITICAL)
            logging.getLogger("huggingface_hub").disabled = True
            logging.getLogger("transformers").setLevel(logging.CRITICAL)
            logging.getLogger("transformers").disabled = True
            logging.getLogger("filelock").setLevel(logging.CRITICAL)
            logging.getLogger("filelock").disabled = True
            logging.getLogger("urllib3").setLevel(logging.CRITICAL)
            logging.getLogger("urllib3").disabled = True
            logging.getLogger("requests").setLevel(logging.CRITICAL)
            logging.getLogger("requests").disabled = True
            logging.getLogger("tqdm").setLevel(logging.CRITICAL)
            logging.getLogger("tqdm").disabled = True

            # disable warnings
            warnings.filterwarnings('ignore')

            # disable tqdm via environment variable
            os.environ['HF_HUB_DISABLE_PROGRESS_BARS'] = '1'
            os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
            os.environ['HF_HUB_DISABLE_IMPLICIT_TOKEN'] = '1'
            os.environ['HF_HUB_VERBOSITY'] = 'error'
            os.environ['TQDM_DISABLE'] = '1'

            # patch tqdm to output nothing
            try:
                import tqdm as tqdm_module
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

                tqdm_module.tqdm = SilentTqdm
                tqdm_module.std.tqdm = SilentTqdm
                if hasattr(tqdm_module, 'auto'):
                    tqdm_module.auto.tqdm = SilentTqdm
            except:
                pass

            # now import huggingface_hub after tqdm patch
            from huggingface_hub import snapshot_download

            if progress_callback:
                progress_callback(0, 100, f"Starting download: {model.display_name}")

            # path to model cache
            hf_cache_name = f"models--{model.repo_id.replace('/', '--')}"
            model_cache_path = self.models_dir / hf_cache_name

            # function for monitoring download progress with metrics
            stop_monitoring = threading.Event()
            start_time = time.time()

            def monitor_download():
                last_size = 0
                last_time = start_time
                speeds = []  # for speed averaging

                while not stop_monitoring.is_set():
                    if model_cache_path.exists():
                        current_size = sum(f.stat().st_size for f in model_cache_path.rglob('*') if f.is_file())
                        current_time = time.time()

                        # calculate speed
                        if current_size > last_size and current_time > last_time:
                            speed = (current_size - last_size) / (current_time - last_time) / (1024 * 1024)  # MB/s
                            speeds.append(speed)
                            if len(speeds) > 5:  # average over last 5 measurements
                                speeds.pop(0)
                            avg_speed = sum(speeds) / len(speeds) if speeds else 0

                            # approximate model size - 800 MB
                            estimated_total = 800 * 1024 * 1024
                            progress = min(int((current_size / estimated_total) * 50), 50)  # up to 50% for model

                            # remaining time
                            if avg_speed > 0:
                                remaining_bytes = estimated_total - current_size
                                eta_seconds = int(remaining_bytes / (avg_speed * 1024 * 1024))
                                eta_str = f"{eta_seconds // 60}m {eta_seconds % 60}s" if eta_seconds >= 60 else f"{eta_seconds}s"
                            else:
                                eta_str = "calculating..."

                            if progress_callback:
                                progress_callback(
                                    progress,
                                    100,
                                    f"Downloading {model.display_name} ({avg_speed:.1f} MB/s, ETA: {eta_str})"
                                )

                            last_size = current_size
                            last_time = current_time

                    time.sleep(0.3)  # update more frequently for smoother progress

            # start monitoring in separate thread
            monitor_thread = threading.Thread(target=monitor_download, daemon=True)
            monitor_thread.start()

            try:
                # capture stderr and stdout to suppress any output
                old_stderr = sys.stderr
                old_stdout = sys.stdout
                sys.stderr = StringIO()
                sys.stdout = StringIO()

                try:
                    # download model to standard HuggingFace cache
                    # max_workers=4 для параллельной загрузки файлов
                    snapshot_download(
                        repo_id=model.repo_id,
                        revision=model.revision,
                        cache_dir=str(self.models_dir),
                        max_workers=4,  # parallel download
                        tqdm_class=None
                    )
                finally:
                    sys.stderr = old_stderr
                    sys.stdout = old_stdout
            finally:
                stop_monitoring.set()
                monitor_thread.join(timeout=1)

            if progress_callback:
                progress_callback(50, 100, f"Model downloaded, downloading tokenizer...")

            # download tokenizer if needed
            if model.tokenizer_repo:
                tokenizer_cache_name = f"models--{model.tokenizer_repo.replace('/', '--')}"
                tokenizer_cache_path = self.models_dir / tokenizer_cache_name

                # monitoring for tokenizer
                stop_monitoring = threading.Event()
                start_time = time.time()

                def monitor_tokenizer():
                    last_size = 0
                    last_time = start_time
                    speeds = []

                    while not stop_monitoring.is_set():
                        if tokenizer_cache_path.exists():
                            current_size = sum(f.stat().st_size for f in tokenizer_cache_path.rglob('*') if f.is_file())
                            current_time = time.time()

                            if current_size > last_size and current_time > last_time:
                                speed = (current_size - last_size) / (current_time - last_time) / (1024 * 1024)
                                speeds.append(speed)
                                if len(speeds) > 5:
                                    speeds.pop(0)
                                avg_speed = sum(speeds) / len(speeds) if speeds else 0

                                estimated_total = 50 * 1024 * 1024
                                progress = 50 + min(int((current_size / estimated_total) * 50), 50)

                                if avg_speed > 0:
                                    remaining_bytes = estimated_total - current_size
                                    eta_seconds = int(remaining_bytes / (avg_speed * 1024 * 1024))
                                    eta_str = f"{eta_seconds}s"
                                else:
                                    eta_str = "calculating..."

                                if progress_callback:
                                    progress_callback(
                                        progress,
                                        100,
                                        f"Downloading tokenizer ({avg_speed:.1f} MB/s, ETA: {eta_str})"
                                    )

                                last_size = current_size
                                last_time = current_time

                        time.sleep(0.3)

                monitor_thread = threading.Thread(target=monitor_tokenizer, daemon=True)
                monitor_thread.start()

                try:
                    old_stderr = sys.stderr
                    old_stdout = sys.stdout
                    sys.stderr = StringIO()
                    sys.stdout = StringIO()

                    try:
                        snapshot_download(
                            repo_id=model.tokenizer_repo,
                            cache_dir=str(self.models_dir),
                            max_workers=4,  # parallel download
                            tqdm_class=None
                        )
                    finally:
                        sys.stderr = old_stderr
                        sys.stdout = old_stdout
                finally:
                    stop_monitoring.set()
                    monitor_thread.join(timeout=1)

            if progress_callback:
                progress_callback(100, 100, f"✓ {model.display_name} downloaded")

            # update status
            model.status = ModelStatus.DOWNLOADED
            self._invalidate_cache()

            return True

        except Exception as e:
            # do not log error, only return via callback
            if progress_callback:
                progress_callback(0, 100, f"✗ Failed: {str(e)}")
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
