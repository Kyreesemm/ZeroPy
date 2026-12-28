# Coded by Kyreesemm (KRM Tech Software), 2026
# This is an open-source project hosted and maintained on GitHub.
# Distributed under the terms of the GPL-3.0 License

import json
import shutil
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, Optional

import requests

from zeropy.utils.logger import get_logger

logger = get_logger()

PYLINGUAL_REPO = "syssec-utd/pylingual"
PYLINGUAL_TAG = "v0.1.0"
PYLINGUAL_COMMIT = "11a1516d84a6c2aa71ec23fbd11e4b99dc8c4a86"
KEEP_ENTRIES = ("pylingual", "LICENSE")
METADATA_FILE = ".zeropy_install.json"


ProgressCallback = Callable[[int, int, str], None]


def _default_install_dir() -> Path:
    return Path(__file__).parent.parent.parent / "sources" / "pylingual"


class PyLingualInstaller:

    def __init__(self, install_dir: Optional[Path] = None):
        self.install_dir = Path(install_dir) if install_dir is not None else _default_install_dir()

    @property
    def package_dir(self) -> Path:
        return self.install_dir / "pylingual"

    @property
    def config_path(self) -> Path:
        return self.package_dir / "decompiler_config.yaml"

    @property
    def metadata_path(self) -> Path:
        return self.install_dir / METADATA_FILE

    def is_installed(self) -> bool:
        return (self.package_dir / "__init__.py").is_file() and self.config_path.is_file()

    def get_installed_info(self) -> Optional[Dict]:
        if not self.metadata_path.is_file():
            return None
        try:
            with open(self.metadata_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else None
        except Exception:
            return None

    def needs_update(self, target_commit: str = PYLINGUAL_COMMIT) -> bool:
        if not self.is_installed():
            return True
        info = self.get_installed_info()
        if not info:
            return True
        return info.get("commit") != target_commit

    @staticmethod
    def _archive_url(ref: str, repo: str = PYLINGUAL_REPO) -> str:
        return f"https://github.com/{repo}/archive/{ref}.tar.gz"

    @staticmethod
    def _validate_rel_path(parts: tuple) -> bool:
        if not parts:
            return False
        for part in parts:
            if part in ("", ".", "..") or "/" in part or "\\" in part:
                return False
        return True

    def extract_archive(self, archive_path: Path, dest_dir: Path) -> None:
        """Safely extract only runtime PyLingual files from a GitHub tarball."""
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_resolved = dest_dir.resolve()
        extracted_pkg = False

        with tarfile.open(archive_path, "r:gz") as tf:
            for member in tf.getmembers():
                # skip symlinks, hardlinks, devices, fifos
                if not (member.isfile() or member.isdir()):
                    continue

                raw_name = member.name.replace("\\", "/")
                if raw_name.startswith("/"):
                    raise ValueError(f"Unsafe absolute path in archive: {member.name}")

                parts = tuple(p for p in raw_name.split("/") if p)
                # GitHub tarballs wrap everything in "<repo>-<ref>/"
                if len(parts) < 2:
                    continue

                rel_parts = parts[1:]
                if rel_parts[0] not in KEEP_ENTRIES:
                    continue
                if not self._validate_rel_path(rel_parts):
                    raise ValueError(f"Unsafe path in archive: {member.name}")

                target_path = (dest_dir.joinpath(*rel_parts)).resolve()
                try:
                    target_path.relative_to(dest_resolved)
                except ValueError:
                    raise ValueError(f"Path traversal detected in archive: {member.name}")

                if member.isdir():
                    target_path.mkdir(parents=True, exist_ok=True)
                else:
                    target_path.parent.mkdir(parents=True, exist_ok=True)
                    src = tf.extractfile(member)
                    if src is None:
                        continue
                    with src, open(target_path, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    if rel_parts[0] == "pylingual":
                        extracted_pkg = True

        if not extracted_pkg or not (dest_dir / "pylingual" / "__init__.py").is_file():
            raise ValueError("Archive does not contain a valid pylingual package")

    def cleanup_extra_files(self) -> int:
        """Remove everything in install_dir except KEEP_ENTRIES and METADATA_FILE."""
        if not self.install_dir.exists():
            return 0

        allowed = set(KEEP_ENTRIES) | {METADATA_FILE}
        removed = 0
        for entry in list(self.install_dir.iterdir()):
            if entry.name in allowed:
                continue
            if entry.is_dir() and not entry.is_symlink():
                shutil.rmtree(entry)
            else:
                entry.unlink()
            removed += 1
        return removed

    def _download_archive(
        self,
        url: str,
        dest_file: Path,
        progress_callback: Optional[ProgressCallback] = None,
        timeout: int = 120,
    ) -> None:
        with requests.get(url, stream=True, timeout=timeout) as resp:
            resp.raise_for_status()
            total = int(resp.headers.get("content-length", 0))
            downloaded = 0

            with open(dest_file, "wb") as f:
                for chunk in resp.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    f.write(chunk)
                    downloaded += len(chunk)
                    if progress_callback:
                        dl_mb = downloaded / (1024 * 1024)
                        if total > 0:
                            pct = min(int((downloaded / total) * 85), 85)
                            tot_mb = total / (1024 * 1024)
                            progress_callback(pct, 100, f"Downloading PyLingual ({dl_mb:.1f}/{tot_mb:.1f} MB)")
                        else:
                            progress_callback(40, 100, f"Downloading PyLingual ({dl_mb:.1f} MB)")

    def _write_metadata(self, target_dir: Path, ref: str, source_url: str, tag: Optional[str]) -> None:
        metadata = {
            "repo": PYLINGUAL_REPO,
            "tag": tag,
            "commit": ref,
            "source_url": source_url,
            "installed_at": datetime.now(timezone.utc).isoformat(),
            "kept_entries": list(KEEP_ENTRIES),
        }
        meta_path = target_dir / METADATA_FILE
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)

    def _swap_into_place(self, staging_dir: Path) -> None:
        self.install_dir.parent.mkdir(parents=True, exist_ok=True)
        backup_dir = self.install_dir.parent / f".{self.install_dir.name}.backup"
        if backup_dir.exists():
            shutil.rmtree(backup_dir)

        had_existing = self.install_dir.exists()
        if had_existing:
            self.install_dir.rename(backup_dir)

        try:
            staging_dir.rename(self.install_dir)
        except Exception:
            if had_existing and backup_dir.exists() and not self.install_dir.exists():
                backup_dir.rename(self.install_dir)
            raise
        else:
            if backup_dir.exists():
                shutil.rmtree(backup_dir)

    def install(
        self,
        ref: Optional[str] = None,
        progress_callback: Optional[ProgressCallback] = None,
        force: bool = False,
    ) -> bool:
        target_ref = ref or PYLINGUAL_COMMIT
        tag = PYLINGUAL_TAG if ref is None or ref in (PYLINGUAL_TAG, PYLINGUAL_COMMIT) else ref

        if not force and ref is None and not self.needs_update(target_ref):
            self.cleanup_extra_files()
            if progress_callback:
                progress_callback(100, 100, f"PyLingual {PYLINGUAL_TAG} is already up to date")
            return True

        url = self._archive_url(target_ref)
        temp_root = None

        try:
            if progress_callback:
                progress_callback(0, 100, f"Preparing PyLingual ({tag})...")

            self.install_dir.parent.mkdir(parents=True, exist_ok=True)
            temp_root = Path(tempfile.mkdtemp(prefix=".pylingual_tmp_", dir=str(self.install_dir.parent)))
            archive_path = temp_root / "pylingual.tar.gz"
            staging_dir = temp_root / "staging"

            self._download_archive(url, archive_path, progress_callback=progress_callback)

            if progress_callback:
                progress_callback(90, 100, "Extracting runtime files (removing extras)...")

            self.extract_archive(archive_path, staging_dir)
            self._write_metadata(staging_dir, ref=target_ref, source_url=url, tag=tag)

            if progress_callback:
                progress_callback(96, 100, "Finalizing installation...")

            self._swap_into_place(staging_dir)

            if progress_callback:
                progress_callback(100, 100, f"PyLingual ({tag}) installed")
            return True

        except Exception as e:
            logger.error(f"Failed to install PyLingual: {e}")
            if progress_callback:
                progress_callback(0, 100, f"Failed: {e}")
            return False

        finally:
            if temp_root and temp_root.exists():
                shutil.rmtree(temp_root, ignore_errors=True)

    def uninstall(self) -> bool:
        try:
            if self.install_dir.exists():
                shutil.rmtree(self.install_dir)
            return True
        except Exception as e:
            logger.error(f"Failed to remove PyLingual: {e}")
            return False


def get_pylingual_installer(install_dir: Optional[Path] = None) -> PyLingualInstaller:
    return PyLingualInstaller(install_dir=install_dir)
