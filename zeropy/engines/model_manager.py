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
    python_version: str  # e.g., "3.10" or "shared"
    model_type: str  # "segmenter" or "statement"
    repo_id: str  # HuggingFace repo ID
    revision: str  # Git revision/branch
    tokenizer_repo: Optional[str] = None  # tokenizer repo ID
    adapter_repo: Optional[str] = None  # optional LoRA/PEFT adapter repo
    adapter_revision: str = "main"
    architecture: str = "per_version"  # "per_version", "shared", or "shared_lora"
    is_shared: bool = False
    local_path: Optional[Path] = None
    status: ModelStatus = ModelStatus.NOT_DOWNLOADED
    size_mb: Optional[float] = None

    @property
    def display_name(self) -> str:
        if self.is_shared or self.python_version == "shared":
            return f"Shared - {self.model_type.title()}"
        return f"Python {self.python_version} - {self.model_type.title()}"

    @property
    def version_key(self) -> str:
        return "shared" if self.is_shared else f"v{self.python_version}"


def sort_python_versions(versions) -> List[str]:
    def key(v: str):
        if v == "shared":
            return (0, (0,))
        try:
            return (1, tuple(int(part) for part in v.split(".")))
        except ValueError:
            return (2, (0,))

    return sorted(versions, key=key)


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

        with open(self.config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f) or {}

    @staticmethod
    def _is_universal_config(config: Dict) -> bool:
        return (
            isinstance(config, dict)
            and "SEGMENTATION_MODEL" in config
            and "STATEMENT_MODEL" in config
            and not any(isinstance(k, str) and k.startswith("v") for k in config.keys())
        )

    def get_config_architecture(self) -> str:
        config = self._load_config()
        if not config:
            return "unknown"
        if self._is_universal_config(config):
            return "shared"
        for version_config in config.values():
            if not isinstance(version_config, dict):
                continue
            for section in ("SEGMENTATION_MODEL", "STATEMENT_MODEL"):
                model_cfg = version_config.get(section, {})
                if isinstance(model_cfg, dict) and ("ADAPTER" in model_cfg or "LORA" in model_cfg):
                    return "shared_lora"
        return "per_version"

    def _repo_is_downloaded(self, repo_id: Optional[str]) -> bool:
        if not repo_id:
            return False
        hf_cache_name = f"models--{repo_id.replace('/', '--')}"
        model_cache_path = self.models_dir / hf_cache_name
        if not model_cache_path.exists():
            return False
        snapshots_dir = model_cache_path / "snapshots"
        return snapshots_dir.exists() and any(snapshots_dir.iterdir())

    def _status_for_repos(self, repo_id: str, adapter_repo: Optional[str] = None) -> ModelStatus:
        if not self._repo_is_downloaded(repo_id):
            return ModelStatus.NOT_DOWNLOADED
        if adapter_repo and not self._repo_is_downloaded(adapter_repo):
            return ModelStatus.NOT_DOWNLOADED
        return ModelStatus.DOWNLOADED

    def _extract_adapter_info(self, model_cfg: Dict) -> Tuple[Optional[str], str]:
        adapter = model_cfg.get("ADAPTER") or model_cfg.get("LORA")
        if isinstance(adapter, dict):
            return adapter.get("REPO"), adapter.get("REVISION", "main")
        if isinstance(adapter, str):
            return adapter, "main"
        return None, "main"

    def get_available_models(self) -> List[ModelInfo]:
        if self._models_cache is not None:
            return self._models_cache

        config = self._load_config()
        models: List[ModelInfo] = []

        if not config:
            self._models_cache = models
            return models

        if self._is_universal_config(config):
            tok_cfg = config.get("TOKENIZER", {})
            shared_tokenizer = tok_cfg.get("REPO") if isinstance(tok_cfg, dict) else None
            for section, model_type in (("SEGMENTATION_MODEL", "segmenter"), ("STATEMENT_MODEL", "statement")):
                model_cfg = config.get(section, {})
                if not isinstance(model_cfg, dict) or not model_cfg.get("REPO"):
                    continue
                adapter_repo, adapter_rev = self._extract_adapter_info(model_cfg)
                arch = "shared_lora" if adapter_repo else "shared"
                repo_id = model_cfg["REPO"]
                models.append(
                    ModelInfo(
                        python_version="shared",
                        model_type=model_type,
                        repo_id=repo_id,
                        revision=model_cfg.get("REVISION", "main"),
                        tokenizer_repo=model_cfg.get("TOKENIZER") or shared_tokenizer,
                        adapter_repo=adapter_repo,
                        adapter_revision=adapter_rev,
                        architecture=arch,
                        is_shared=True,
                        local_path=self._get_model_path("shared", model_type),
                        status=self._status_for_repos(repo_id, adapter_repo),
                    )
                )
        else:
            for version_key, version_config in config.items():
                if not isinstance(version_key, str) or not isinstance(version_config, dict):
                    continue
                py_version = version_key.lstrip("v")

                for section, model_type in (("SEGMENTATION_MODEL", "segmenter"), ("STATEMENT_MODEL", "statement")):
                    model_cfg = version_config.get(section, {})
                    if not isinstance(model_cfg, dict) or not model_cfg.get("REPO"):
                        continue
                    adapter_repo, adapter_rev = self._extract_adapter_info(model_cfg)
                    arch = "shared_lora" if adapter_repo else "per_version"
                    repo_id = model_cfg["REPO"]
                    models.append(
                        ModelInfo(
                            python_version=py_version,
                            model_type=model_type,
                            repo_id=repo_id,
                            revision=model_cfg.get("REVISION", "main"),
                            tokenizer_repo=model_cfg.get("TOKENIZER"),
                            adapter_repo=adapter_repo,
                            adapter_revision=adapter_rev,
                            architecture=arch,
                            is_shared=False,
                            local_path=self._get_model_path(py_version, model_type),
                            status=self._status_for_repos(repo_id, adapter_repo),
                        )
                    )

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
        if py_version == "shared":
            return self.models_dir / "shared" / model_type
        return self.models_dir / f"py{py_version.replace('.', '')}" / model_type

    def _check_model_status(self, py_version: str, model_type: str) -> ModelStatus:
        config = self._load_config()
        section = "SEGMENTATION_MODEL" if model_type == "segmenter" else "STATEMENT_MODEL"

        if self._is_universal_config(config):
            model_cfg = config.get(section, {})
        else:
            version_key = f"v{py_version}"
            if version_key not in config:
                return ModelStatus.NOT_DOWNLOADED
            model_cfg = config[version_key].get(section, {})

        repo_id = model_cfg.get("REPO", "") if isinstance(model_cfg, dict) else ""
        if not repo_id:
            return ModelStatus.NOT_DOWNLOADED

        adapter_repo, _ = self._extract_adapter_info(model_cfg)
        return self._status_for_repos(repo_id, adapter_repo)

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
        seen = set()
        total = 0
        for f in path.rglob('*'):
            try:
                if not f.is_file():
                    continue
                resolved = f.resolve()
                st = resolved.stat()
                file_key = (st.st_dev, st.st_ino)
                if file_key in seen:
                    continue
                seen.add(file_key)
                total += st.st_size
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
            adapter_total = (
                self._get_repo_size_bytes(model.adapter_repo, model.adapter_revision)
                if model.adapter_repo
                else 0
            )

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

            steps = [(model.repo_id, model.revision, model.display_name, model_total)]
            if model.adapter_repo:
                steps.append((model.adapter_repo, model.adapter_revision, f"{model.display_name} (adapter)", adapter_total))
            if model.tokenizer_repo:
                steps.append((model.tokenizer_repo, None, f"{model.display_name} (tokenizer)", tok_total))

            # allocate progress bar shares by actual byte count when known
            if all(size and size > 0 for _, _, _, size in steps):
                grand_total = sum(size for _, _, _, size in steps)
                spans = [max(1, int((size / grand_total) * 100)) for _, _, _, size in steps]
            elif len(steps) == 1:
                spans = [100]
            elif len(steps) == 2:
                spans = [85, 15]
            else:
                spans = [75, 10, 15]

            pct_cursor = 0
            for idx, (repo_id, revision, label, total_bytes) in enumerate(steps):
                span = (100 - pct_cursor) if idx == len(steps) - 1 else spans[idx]
                cache_path = self.models_dir / f"models--{repo_id.replace('/', '--')}"
                download_with_monitor(
                    repo_id=repo_id,
                    revision=revision,
                    label=label,
                    cache_path=cache_path,
                    total_bytes=total_bytes,
                    pct_start=pct_cursor,
                    pct_span=span,
                )
                pct_cursor += span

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

    def _repo_still_used(self, repo_id: str, excluding: ModelInfo) -> bool:
        for other in self.get_available_models():
            if other.repo_id == excluding.repo_id and other.python_version == excluding.python_version and other.model_type == excluding.model_type:
                continue
            if other.status != ModelStatus.DOWNLOADED:
                continue
            if repo_id in (other.repo_id, other.tokenizer_repo, other.adapter_repo):
                return True
        return False

    def delete_model(self, model: ModelInfo) -> bool:

        try:
            if model.status != ModelStatus.DOWNLOADED:
                logger.warning(f"Model {model.display_name} is not downloaded")
                return False

            import shutil

            repos_to_remove = [model.repo_id]
            if model.adapter_repo:
                repos_to_remove.append(model.adapter_repo)
            if model.tokenizer_repo:
                repos_to_remove.append(model.tokenizer_repo)

            for repo_id in repos_to_remove:
                if self._repo_still_used(repo_id, excluding=model):
                    continue
                cache_path = self.models_dir / f"models--{repo_id.replace('/', '--')}"
                if cache_path.exists():
                    shutil.rmtree(cache_path)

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
            total_bytes = 0
            repos = [model.repo_id]
            if model.adapter_repo:
                repos.append(model.adapter_repo)
            if model.tokenizer_repo:
                repos.append(model.tokenizer_repo)

            seen_repos = set()
            for repo_id in repos:
                if repo_id in seen_repos:
                    continue
                seen_repos.add(repo_id)
                cache_path = self.models_dir / f"models--{repo_id.replace('/', '--')}"
                total_bytes += self._get_dir_size_bytes(cache_path)

            return total_bytes / (1024 * 1024)

        except Exception as e:
            logger.error(f"Failed to calculate size for {model.display_name}: {e}")
            return None

    def get_total_size(self) -> float:
        seen_repos = set()
        total_bytes = 0
        for model in self.get_downloaded_models():
            for repo_id in (model.repo_id, model.adapter_repo, model.tokenizer_repo):
                if not repo_id or repo_id in seen_repos:
                    continue
                seen_repos.add(repo_id)
                cache_path = self.models_dir / f"models--{repo_id.replace('/', '--')}"
                total_bytes += self._get_dir_size_bytes(cache_path)
        return total_bytes / (1024 * 1024)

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
            'architecture': self.get_config_architecture(),
            'versions': versions
        }


def get_model_manager() -> PyLingualModelManager:
    return PyLingualModelManager()
