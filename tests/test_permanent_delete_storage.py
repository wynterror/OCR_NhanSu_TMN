from hashlib import sha256
import os
import stat
from types import SimpleNamespace

import pytest

from app import storage


@pytest.fixture
def original(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'STORAGE_ROOT', tmp_path)
    raw = b'synthetic original'
    digest = sha256(raw).hexdigest()
    relative = f'images/2026/11/{digest}.png'
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    path.write_bytes(raw)
    return relative, digest, path


@pytest.mark.parametrize('unsafe', ['../{path}', 'images/2026/11/../../{digest}.png', '{path}.txt'])
def test_refuses_noncanonical_path(original, unsafe):
    relative, digest, path = original
    with pytest.raises(ValueError):
        storage.remove_unreferenced_original(unsafe.format(path=relative, digest=digest), digest)
    assert path.read_bytes() == b'synthetic original'


def test_refuses_different_file_bytes(original):
    relative, digest, path = original
    path.write_bytes(b'different bytes')
    with pytest.raises(ValueError, match='digest'):
        storage.remove_unreferenced_original(relative, digest)
    assert path.read_bytes() == b'different bytes'


def test_refuses_symlink_or_reparse_component(original, monkeypatch):
    relative, digest, path = original
    path_type = type(path)
    real_lstat = path_type.lstat
    def lstat(target):
        if target == path.parent:
            return SimpleNamespace(st_mode=stat.S_IFLNK)
        return real_lstat(target)
    with monkeypatch.context() as patch:
        patch.setattr(path_type, 'lstat', lstat)
        with pytest.raises(ValueError, match='symbolic link'):
            storage.remove_unreferenced_original(relative, digest)
    assert path.exists()


def test_safe_cleanup_can_recover_if_file_is_already_missing(original):
    relative, digest, path = original
    assert storage.remove_unreferenced_original(relative, digest) is True
    assert storage.remove_unreferenced_original(relative, digest) is False
    assert not os.path.lexists(path)
