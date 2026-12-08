from pathlib import Path
from unittest.mock import patch

import pytest

from flow.models import manager


@pytest.fixture(autouse=True)
def isolated_models_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(manager, "MODELS_DIR", tmp_path / "models")


def _write_complete_model(directory, vocab_name="vocabulary.json"):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "config.json").write_text("{}")
    (directory / "model.bin").write_bytes(b"x" * 10)
    (directory / "tokenizer.json").write_text("{}")
    (directory / vocab_name).write_text("[]")


def test_verify_false_for_missing_directory():
    assert manager.verify("base.en") is False


def test_verify_false_when_required_file_missing():
    directory = manager.MODELS_DIR / "base.en"
    _write_complete_model(directory)
    (directory / "model.bin").unlink()
    assert manager.verify("base.en") is False


def test_verify_false_when_required_file_empty():
    directory = manager.MODELS_DIR / "base.en"
    _write_complete_model(directory)
    (directory / "model.bin").write_bytes(b"")
    assert manager.verify("base.en") is False


def test_verify_true_when_complete():
    _write_complete_model(manager.MODELS_DIR / "base.en")
    assert manager.verify("base.en") is True


def test_download_unknown_model_raises_keyerror():
    with pytest.raises(KeyError):
        manager.download("not-a-real-model")


def test_download_success_verifies_and_returns_path(monkeypatch):
    import hashlib

    monkeypatch.setattr(manager.CATALOG["base.en"], "sha256", hashlib.sha256(b"x" * 10).hexdigest())

    def fake_download_model(repo, output_dir, revision=None):
        assert (repo, revision) == ("Systran/faster-whisper-base.en", manager.CATALOG["base.en"].revision)
        _write_complete_model(Path(output_dir))

    with patch("flow.models.manager.download_model", side_effect=fake_download_model):
        path = manager.download("base.en")
    assert path == manager.MODELS_DIR / "base.en"
    assert manager.verify("base.en") is True


def test_download_incomplete_raises_and_leaves_partial_files():
    def fake_download_model(name, output_dir, revision=None):
        directory = Path(output_dir)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "config.json").write_text("{}")
        (directory / "tokenizer.json").write_text("{}")

    with patch("flow.models.manager.download_model", side_effect=fake_download_model):
        with pytest.raises(manager.IncompleteDownloadError):
            manager.download("base.en")
    assert (manager.MODELS_DIR / "base.en" / "config.json").exists()


def test_delete_removes_directory(tmp_path):
    directory = manager.MODELS_DIR / "base.en"
    _write_complete_model(directory)
    active_path = tmp_path / "active-model.txt"
    manager.set_active("base.en", path=active_path)
    with patch("flow.models.manager.ACTIVE_MODEL_PATH", active_path):
        manager.delete("base.en")
    assert not directory.exists()
    assert manager.get_active(path=active_path) is None


def test_active_round_trip(tmp_path):
    path = tmp_path / "active-model.txt"
    manager.set_active("small.en", path=path)
    assert manager.get_active(path=path) == "small.en"
    manager.set_active(None, path=path)
    assert manager.get_active(path=path) is None


def test_http_download_with_sha256_and_resume(tmp_path, monkeypatch):
    payload = b"0123456789abcdef" * 1024
    sha = manager.hashlib.sha256(payload).hexdigest()
    monkeypatch.setitem(manager.CATALOG, "fixture", manager.CatalogEntry(1, "en", "MIT", sha256=sha, url="http://example/model.bin"))

    calls = {"n": 0}

    class Resp:
        def __init__(self, status, headers, body):
            self.status_code = status
            self.headers = headers
            self._body = body
        def raise_for_status(self):
            if self.status_code >= 400 and self.status_code != 416:
                raise RuntimeError(self.status_code)
        def iter_content(self, chunk_size=8192):
            for i in range(0, len(self._body), chunk_size):
                yield self._body[i:i+chunk_size]
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake_get(url, stream=True, headers=None, timeout=30):
        calls["n"] += 1
        rng = headers.get("Range") if headers else None
        if rng == "bytes=4096-":
            return Resp(206, {"Content-Length": str(len(payload)-4096)}, payload[4096:])
        return Resp(200, {"Content-Length": str(len(payload))}, payload[:4096])

    with patch("flow.models.manager.requests.get", side_effect=fake_get):
        with pytest.raises(manager.IncompleteDownloadError):
            manager.download("fixture")
        # resume should request range
        path = manager.download("fixture")
    assert path.exists()
    assert calls["n"] >= 2


def test_http_download_bad_sha256_raises(tmp_path, monkeypatch):
    payload = b"bad"
    monkeypatch.setitem(manager.CATALOG, "badfix", manager.CatalogEntry(1, "en", "MIT", sha256="0"*64, url="http://example/model.bin"))
    class Resp:
        status_code=200
        headers={"Content-Length": str(len(payload))}
        def raise_for_status(self): pass
        def iter_content(self, chunk_size=8192): yield payload
        def __enter__(self): return self
        def __exit__(self,*a): return False
    with patch("flow.models.manager.requests.get", return_value=Resp()):
        with pytest.raises(manager.ChecksumError):
            manager.download("badfix")


def test_download_rejects_model_bin_that_does_not_match_pinned_hash():
    with patch("flow.models.manager.download_model", side_effect=lambda r, output_dir, revision=None: _write_complete_model(Path(output_dir))):
        with pytest.raises(manager.ChecksumError):
            manager.download("base.en")
    assert not (manager.MODELS_DIR / "base.en" / "model.bin").exists()
    assert manager.verify("base.en") is False


def test_every_catalog_entry_is_pinned():
    for name, entry in manager.CATALOG.items():
        assert entry.repo and len(entry.revision) == 40 and len(entry.sha256) == 64, name


def test_import_model_copies_and_activates(tmp_path):
    source = tmp_path / "my-model"
    _write_complete_model(source)
    active = tmp_path / "active.txt"
    with patch.object(manager, "ACTIVE_MODEL_PATH", active):
        assert manager.import_model(source) == "my-model"
        assert manager.get_active() == "my-model"
    assert manager.verify("my-model")
    assert manager.downloaded_bytes("my-model") > 0


def test_import_model_rejects_incomplete_or_clashing_folders(tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(manager.IncompleteDownloadError):
        manager.import_model(empty)
    source = tmp_path / "m"
    _write_complete_model(source)
    with patch.object(manager, "ACTIVE_MODEL_PATH", tmp_path / "a.txt"):
        manager.import_model(source)
        with pytest.raises(FileExistsError):
            manager.import_model(source)
        with pytest.raises(ValueError):
            manager.import_model(source, name="../escape")


@pytest.mark.parametrize("name", ["", ".", "..", "../x", "a/b", "/abs"])
def test_unsafe_model_names_never_touch_the_filesystem(tmp_path, name):
    # Regression: `pinky-flow models delete ..` used to rmtree the folder above MODELS_DIR.
    victim = manager.MODELS_DIR.parent / "keep.txt"
    victim.parent.mkdir(parents=True, exist_ok=True)
    victim.write_text("x")
    with pytest.raises(ValueError):
        manager.delete(name)
    with pytest.raises(ValueError):
        manager.set_active(name, path=tmp_path / "active.txt")
    assert victim.exists() and manager.MODELS_DIR.parent.exists()
    assert not manager.verify(name)
