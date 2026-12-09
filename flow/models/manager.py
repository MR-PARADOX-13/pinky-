"""Model manager (Phase 12): catalog, download, verify, delete, switch.

Supports faster-whisper model repos and direct HTTP fixture/file downloads for
tests. Downloads are resumable when server supports Range; sha256 is verified
when provided.
"""

import hashlib
import re
import shutil
from pathlib import Path
from typing import Callable, Optional

import requests
from faster_whisper.utils import download_model

from config import ACTIVE_MODEL_PATH, MODELS_DIR

class CatalogEntry:
    def __init__(self, approx_size_mb: int, language: str, license: str, sha256: str | None = None, url: str | None = None,
                 source: str = "faster-whisper", repo: str | None = None, revision: str | None = None):
        self.approx_size_mb = approx_size_mb
        self.language = language
        self.license = license
        # For faster-whisper entries: sha256 of model.bin at `revision`.
        self.sha256 = sha256
        self.url = url
        self.source = source
        self.repo = repo
        self.revision = revision


# Pinned to a Hugging Face commit; model.bin sha256 = that commit's LFS hash
# (fetched 2026-12-03, base.en cross-checked against a local HF cache blob).
CATALOG = {
    "tiny.en": CatalogEntry(75, "en", "MIT", repo="Systran/faster-whisper-tiny.en",
                            revision="0d3d19a32d3338f10357c0889762bd8d64bbdeba",
                            sha256="1a5afae06a4db91c975c9a9d78be5cc110ee4ea022ad57d55492e4550e936b2a"),
    "base.en": CatalogEntry(145, "en", "MIT", repo="Systran/faster-whisper-base.en",
                            revision="3d3d5dee26484f91867d81cb899cfcf72b96be6c",
                            sha256="2a166925539a16005f14ff328359f9b9adb9dc4fb631bb3b227526862e93e2ef"),
    "small.en": CatalogEntry(484, "en", "MIT", repo="Systran/faster-whisper-small.en",
                             revision="d1d751a5f8271d482d14ca55d9e2deeebbae577f",
                             sha256="62b2a45b05ee59acb4a5341b33ee35e041395d378d418a18acfe4c9e768ee37a"),
    "distil-small.en": CatalogEntry(332, "en", "MIT", repo="Systran/faster-distil-whisper-small.en",
                                    revision="ef77d90526ccd62cde3808ee70626a01e5cf83e4",
                                    sha256="1187de3982cdcf962a2fb8f797e429fb4651b875b18fe9ce50b58b52fc9072b7"),
    # Multilingual (Hindi, Telugu, ... and English): needed for any language but English.
    "base": CatalogEntry(145, "multilingual", "MIT", repo="Systran/faster-whisper-base",
                         revision="ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66",
                         sha256="d01c3014881c9c6f3133c182f3d2887eb6ca1c789a7538c5c007196857a0a6a9"),
    "small": CatalogEntry(484, "multilingual", "MIT", repo="Systran/faster-whisper-small",
                          revision="536b0662742c02347bc0e980a01041f333bce120",
                          sha256="3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671"),
    "large-v3-turbo": CatalogEntry(1618, "multilingual", "MIT", repo="mobiuslabsgmbh/faster-whisper-large-v3-turbo",
                                   revision="0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf",
                                   sha256="e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da"),
}

_REQUIRED_FILES = ("config.json", "model.bin", "tokenizer.json")
_VOCAB_GLOB = "vocabulary.*"


class IncompleteDownloadError(RuntimeError):
    """A required file is missing or empty after download."""


class ChecksumError(RuntimeError):
    pass


def list_catalog() -> dict:
    return dict(CATALOG)


def _check_name(name: str) -> str:
    # Names become paths under MODELS_DIR, and delete() rmtree's them.
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", name) or name in (".", ".."):
        raise ValueError(f"invalid model name {name!r}")
    return name


def _model_dir(name: str) -> Path:
    return MODELS_DIR / _check_name(name)


def verify(name: str) -> bool:
    """True if every required file is present and non-empty."""
    try:
        directory = _model_dir(name)
    except ValueError:
        return False
    if not directory.is_dir():
        return False
    for filename in _REQUIRED_FILES:
        path = directory / filename
        if not path.is_file() or path.stat().st_size == 0:
            return False
    if not any(p.stat().st_size > 0 for p in directory.glob(_VOCAB_GLOB)):
        return False
    return True


def is_downloaded(name: str) -> bool:
    return verify(name)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _download_http(url: str, dest: Path, *, sha256: str | None = None, progress: Callable[[int, int | None], None] | None = None) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    resume = tmp.stat().st_size if tmp.exists() else 0
    headers = {"Range": f"bytes={resume}-"} if resume else {}
    total = None
    with requests.get(url, stream=True, headers=headers, timeout=30) as r:
        if r.status_code == 416 and tmp.exists():
            pass
        else:
            r.raise_for_status()
            mode = "ab" if r.status_code == 206 and resume else "wb"
            if mode == "wb":
                resume = 0
            content_length = r.headers.get("Content-Length")
            total = int(content_length) + resume if content_length else None
            downloaded = resume
            with tmp.open(mode) as f:
                for chunk in r.iter_content(chunk_size=1024 * 256):
                    if not chunk:
                        continue
                    f.write(chunk)
                    downloaded += len(chunk)
                    if progress:
                        progress(downloaded, total)
    if not tmp.exists():
        raise IncompleteDownloadError(f"missing download temp file for {dest.name}")
    if sha256:
        if total is not None and tmp.stat().st_size < total:
            raise IncompleteDownloadError(f"incomplete download for {dest.name}")
        if _sha256_file(tmp) != sha256.lower():
            tmp.unlink(missing_ok=True)
            raise ChecksumError(f"sha256 mismatch for {dest.name}")
    tmp.replace(dest)


def download(name: str, *, progress: Callable[[int, int | None], None] | None = None) -> Path:
    if name not in CATALOG:
        raise KeyError(f"Unknown model {name!r}, must be one of {sorted(CATALOG)}")

    entry = CATALOG[name]
    directory = _model_dir(name)
    directory.parent.mkdir(parents=True, exist_ok=True)

    if entry.url:
        filename = Path(entry.url).name or "model.bin"
        _download_http(entry.url, directory / filename, sha256=entry.sha256, progress=progress)
        # minimal required metadata for HTTP fixtures
        (directory / "config.json").write_text("{}")
        (directory / "tokenizer.json").write_text("{}")
        vocab = directory / "vocabulary.json"
        if not vocab.exists():
            vocab.write_text("[]")
    else:
        download_model(entry.repo or name, output_dir=str(directory), revision=entry.revision)
        model_bin = directory / "model.bin"
        if entry.sha256 and model_bin.is_file() and _sha256_file(model_bin) != entry.sha256:
            model_bin.unlink()
            raise ChecksumError(f"{name}: model.bin does not match the pinned sha256 - deleted, retry the download")

    if not verify(name):
        raise IncompleteDownloadError(
            f"{name}: download incomplete in {directory} - retry to resume/fetch missing files"
        )
    return directory


def downloaded_bytes(name: str) -> int:
    """Bytes on disk so far for `name` (partial files included), for progress."""
    directory = _model_dir(name)
    return sum(p.stat().st_size for p in directory.rglob("*") if p.is_file()) if directory.exists() else 0


def import_model(source: Path, name: Optional[str] = None) -> str:
    """Copies a local faster-whisper (CTranslate2) model folder into the models
    dir and makes it active. Returns the name it was stored under."""
    source = Path(source)
    missing = [f for f in _REQUIRED_FILES if not (source / f).is_file() or (source / f).stat().st_size == 0]
    if missing or not any(source.glob(_VOCAB_GLOB)):
        raise IncompleteDownloadError(
            f"{source} is not a faster-whisper model folder (missing: {', '.join(missing) or 'vocabulary.*'})"
        )
    name = _check_name(name or source.name)
    destination = _model_dir(name)
    if destination.exists():
        raise FileExistsError(f"a model named {name!r} already exists")
    shutil.copytree(source, destination)
    set_active(name)
    return name


def delete(name: str) -> None:
    directory = _model_dir(name)
    if directory.exists():
        shutil.rmtree(directory)
    if get_active() == name:
        set_active(None)


def get_active(path: Optional[Path] = None) -> Optional[str]:
    path = path or ACTIVE_MODEL_PATH
    try:
        name = path.read_text().strip()
        return name or None
    except FileNotFoundError:
        return None


def set_active(name: Optional[str], path: Optional[Path] = None) -> None:
    path = path or ACTIVE_MODEL_PATH
    if name is None:
        path.unlink(missing_ok=True)
        return
    _check_name(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(name + "\n")


def get_active_model_path(path: Optional[Path] = None) -> Optional[Path]:
    """The local directory of the active Model Manager choice, if one is
    set AND actually downloaded - None means "use config.WHISPER_MODEL",
    today's unchanged default for anyone who never touches this."""
    name = get_active(path)
    if name is None:
        return None
    directory = _model_dir(name)
    return directory if verify(name) else None
