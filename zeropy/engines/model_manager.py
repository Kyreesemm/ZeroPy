"""Model manager for PyLingual ML models"""

import os
import yaml
from pathlib import Path
from typing import Optional, List, Dict, Tuple
from dataclasses import dataclass
from enum import Enum

from zeropy.utils.logger import get_logger

logger = get_logger()


class ModelStatus(Enum):
    """Status of a model"""
    NOT_DOWNLOADED = "not_downloaded"
    DOWNLOADING = "downloading"
    DOWNLOADED = "downloaded"
    CORRUPTED = "corrupted"


@dataclass
class ModelInfo:
    """Information about a PyLingual model"""
    python_version: str  # e.g., "3.10"
    model_type: str  # "segmenter" or "statement"
    repo_id: str  # HuggingFace repo ID
    revision: str  # Git revision/branch
    tokenizer_repo: Optional[str] = None  # For segmenter models
    local_path: Optional[Path] = None
    status: ModelStatus = ModelStatus.NOT_DOWNLOADED
    size_mb: Optional[float] = None

    @property
    def display_name(self) -> str:
        """Human-readable name"""
        return f"Python {self.python_version} - {self.model_type.title()}"

    @property
    def version_key(self) -> str:
        """Version key for config (e.g., 'v3.10')"""
        return f"v{self.python_version}"


class PyLingualModelManager:
    """Manager for PyLingual ML models"""

    def __init__(self, models_dir: Optional[Path] = None):
        """
        Initialize model manager.

        Args:
            models_dir: Directory to store models (default: project_root/models/)
        """
        if models_dir is None:
            # Default to models/ in project root
            self.models_dir = Path(__file__).parent.parent.parent / "models"
        else:
            self.models_dir = Path(models_dir)

        self.models_dir.mkdir(parents=True, exist_ok=True)

        # Path to PyLingual config
        self.config_path = Path(__file__).parent.parent.parent / "sources" / "pylingual" / "pylingual" / "decompiler_config.yaml"

        self._models_cache: Optional[List[ModelInfo]] = None

    def _load_config(self) -> Dict:
        """Load PyLingual decompiler config"""
        if not self.config_path.exists():
            logger.error(f"PyLingual config not found: {self.config_path}")
            return {}

        with open(self.config_path, 'r') as f:
            return yaml.safe_load(f)

    def get_available_models(self) -> List[ModelInfo]:
        """
        Get list of all available models from PyLingual config.

        Returns:
            List of ModelInfo objects
        """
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

            # Statement model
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
        """
        Get models for specific Python version.

        Args:
            version: Python version (e.g., "3.10", "3.11")

        Returns:
            List of ModelInfo for that version
        """
        all_models = self.get_available_models()
        return [m for m in all_models if m.python_version == version]

    def get_downloaded_models(self) -> List[ModelInfo]:
        """Get list of already downloaded models"""
        all_models = self.get_available_models()
        return [m for m in all_models if m.status == ModelStatus.DOWNLOADED]

    def get_not_downloaded_models(self) -> List[ModelInfo]:
        """Get list of models that are not downloaded"""
        all_models = self.get_available_models()
        return [m for m in all_models if m.status == ModelStatus.NOT_DOWNLOADED]

    def _get_model_path(self, py_version: str, model_type: str) -> Path:
        """Get local path for a model"""
        return self.models_dir / f"py{py_version.replace('.', '')}" / model_type

    def _check_model_status(self, py_version: str, model_type: str) -> ModelStatus:
        """
        Check if model is downloaded.

        Args:
            py_version: Python version (e.g., "3.10")
            model_type: "segmenter" or "statement"

        Returns:
            ModelStatus
        """
        # Получаем repo_id для модели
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

        # HuggingFace хранит модели в формате: models--org--repo-name
        hf_cache_name = f"models--{repo_id.replace('/', '--')}"
        model_cache_path = self.models_dir / hf_cache_name

        if not model_cache_path.exists():
            return ModelStatus.NOT_DOWNLOADED

        # Проверяем наличие snapshots (HuggingFace структура)
        snapshots_dir = model_cache_path / "snapshots"
        if snapshots_dir.exists() and any(snapshots_dir.iterdir()):
            return ModelStatus.DOWNLOADED

        return ModelStatus.NOT_DOWNLOADED

    def download_model(self, model: ModelInfo, progress_callback=None) -> bool:
        """
        Download a model from HuggingFace.

        Args:
            model: ModelInfo to download
            progress_callback: Optional callback(current, total, desc) for progress

        Returns:
            True if successful
        """
        try:
            # Lazy import to avoid loading heavy dependencies
            import logging
            import warnings
            import os
            import threading
            import time
            import sys
            from io import StringIO

            # Полностью отключаем все логи и предупреждения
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

            # Отключаем warnings
            warnings.filterwarnings('ignore')

            # Отключаем tqdm через переменную окружения
            os.environ['HF_HUB_DISABLE_PROGRESS_BARS'] = '1'
            os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
            os.environ['HF_HUB_DISABLE_IMPLICIT_TOKEN'] = '1'
            os.environ['HF_HUB_VERBOSITY'] = 'error'
            os.environ['TQDM_DISABLE'] = '1'

            # Патчим tqdm чтобы он вообще ничего не выводил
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

                # Заменяем все классы tqdm на заглушку
                tqdm_module.tqdm = SilentTqdm
                tqdm_module.std.tqdm = SilentTqdm
                if hasattr(tqdm_module, 'auto'):
                    tqdm_module.auto.tqdm = SilentTqdm
            except:
                pass

            # Теперь импортируем huggingface_hub после патча tqdm
            from huggingface_hub import snapshot_download

            if progress_callback:
                progress_callback(0, 100, f"Starting download: {model.display_name}")

            # Путь к кэшу модели
            hf_cache_name = f"models--{model.repo_id.replace('/', '--')}"
            model_cache_path = self.models_dir / hf_cache_name

            # Функция для мониторинга прогресса загрузки с метриками
            stop_monitoring = threading.Event()
            start_time = time.time()

            def monitor_download():
                last_size = 0
                last_time = start_time
                speeds = []  # Для усреднения скорости

                while not stop_monitoring.is_set():
                    if model_cache_path.exists():
                        current_size = sum(f.stat().st_size for f in model_cache_path.rglob('*') if f.is_file())
                        current_time = time.time()

                        # Вычисляем скорость
                        if current_size > last_size and current_time > last_time:
                            speed = (current_size - last_size) / (current_time - last_time) / (1024 * 1024)  # MB/s
                            speeds.append(speed)
                            if len(speeds) > 5:  # Усредняем по последним 5 измерениям
                                speeds.pop(0)
                            avg_speed = sum(speeds) / len(speeds) if speeds else 0

                            # Примерный размер модели - 800 MB (более реалистично)
                            estimated_total = 800 * 1024 * 1024
                            progress = min(int((current_size / estimated_total) * 50), 50)  # До 50% для модели

                            # Оставшееся время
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

                    time.sleep(0.3)  # Чаще обновляем для более плавного прогресса

            # Запускаем мониторинг в отдельном потоке
            monitor_thread = threading.Thread(target=monitor_download, daemon=True)
            monitor_thread.start()

            try:
                # Перехватываем stderr и stdout для подавления любого вывода
                old_stderr = sys.stderr
                old_stdout = sys.stdout
                sys.stderr = StringIO()
                sys.stdout = StringIO()

                try:
                    # Скачиваем модель в стандартный кэш HuggingFace
                    # max_workers=4 для параллельной загрузки файлов
                    snapshot_download(
                        repo_id=model.repo_id,
                        revision=model.revision,
                        cache_dir=str(self.models_dir),
                        max_workers=4,  # Параллельная загрузка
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

            # Скачиваем токенизатор если нужен
            if model.tokenizer_repo:
                tokenizer_cache_name = f"models--{model.tokenizer_repo.replace('/', '--')}"
                tokenizer_cache_path = self.models_dir / tokenizer_cache_name

                # Мониторинг для токенизатора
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

                                estimated_total = 50 * 1024 * 1024  # 50 MB для токенизатора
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
                            max_workers=4,  # Параллельная загрузка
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

            # Update status
            model.status = ModelStatus.DOWNLOADED
            self._invalidate_cache()

            return True

        except Exception as e:
            # Не выводим ошибку в лог, только возвращаем через callback
            if progress_callback:
                progress_callback(0, 100, f"✗ Failed: {str(e)}")
            return False

    def delete_model(self, model: ModelInfo) -> bool:
        """
        Delete a downloaded model.

        Args:
            model: ModelInfo to delete

        Returns:
            True if successful
        """
        try:
            if model.status != ModelStatus.DOWNLOADED:
                logger.warning(f"Model {model.display_name} is not downloaded")
                return False

            import shutil

            # Удаляем модель из HuggingFace кэша
            hf_cache_name = f"models--{model.repo_id.replace('/', '--')}"
            model_cache_path = self.models_dir / hf_cache_name

            if model_cache_path.exists():
                shutil.rmtree(model_cache_path)

            # Удаляем токенизатор если есть
            if model.tokenizer_repo:
                tokenizer_cache_name = f"models--{model.tokenizer_repo.replace('/', '--')}"
                tokenizer_cache_path = self.models_dir / tokenizer_cache_name
                if tokenizer_cache_path.exists():
                    shutil.rmtree(tokenizer_cache_path)

            # Update status
            model.status = ModelStatus.NOT_DOWNLOADED
            self._invalidate_cache()

            return True

        except Exception as e:
            logger.error(f"Failed to delete {model.display_name}: {e}")
            return False

    def get_model_size(self, model: ModelInfo) -> Optional[float]:
        """
        Get size of downloaded model in MB.

        Args:
            model: ModelInfo

        Returns:
            Size in MB or None if not downloaded
        """
        if model.status != ModelStatus.DOWNLOADED:
            return None

        try:
            total_size = 0

            # Размер модели
            hf_cache_name = f"models--{model.repo_id.replace('/', '--')}"
            model_cache_path = self.models_dir / hf_cache_name

            if model_cache_path.exists():
                for path in model_cache_path.rglob('*'):
                    if path.is_file():
                        total_size += path.stat().st_size

            # Размер токенизатора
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
        """Get total size of all downloaded models in MB"""
        total = 0.0
        for model in self.get_downloaded_models():
            size = self.get_model_size(model)
            if size:
                total += size
        return total

    def setup_environment_for_local_models(self):
        """
        Setup environment variables to use local models directory.
        Call this before importing PyLingual modules.
        """
        os.environ['HF_HOME'] = str(self.models_dir)
        os.environ['TRANSFORMERS_CACHE'] = str(self.models_dir)
        os.environ['HF_HUB_CACHE'] = str(self.models_dir)
        logger.info(f"Set HuggingFace cache to: {self.models_dir}")

    def _invalidate_cache(self):
        """Invalidate models cache to force reload"""
        self._models_cache = None

    def get_summary(self) -> Dict:
        """
        Get summary of model manager state.

        Returns:
            Dictionary with summary info
        """
        all_models = self.get_available_models()
        downloaded = self.get_downloaded_models()

        # Group by Python version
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
    """Get singleton instance of model manager"""
    return PyLingualModelManager()
