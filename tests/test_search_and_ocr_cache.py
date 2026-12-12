import pytest

from app import ocr
from app.search import ACCENT_SOURCE, ACCENT_TARGET, fold_accents


def test_fold_accents_covers_vietnamese_both_cases():
    vowels = 'àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ'
    assert fold_accents(vowels + vowels.upper()) == ('a' * 17 + 'e' * 11 + 'i' * 5 + 'o' * 17 + 'u' * 11 + 'y' * 5 + 'd') * 2
    assert fold_accents('Nguyễn Văn ĐẠT') == 'nguyen van dat'
    assert len(ACCENT_SOURCE) == len(ACCENT_TARGET) and ACCENT_TARGET.isascii()


@pytest.fixture
def fresh_language_cache(monkeypatch):
    monkeypatch.setattr(ocr, '_language_cache', None)


def test_language_lookup_is_cached_but_failures_are_not(monkeypatch, fresh_language_cache):
    calls = []

    def lookup(config=''):
        calls.append(1)
        if len(calls) == 1:
            raise OSError('tesseract missing')
        return ['eng', 'vie']

    monkeypatch.setattr(ocr.pytesseract, 'get_languages', lookup)
    assert ocr.available_languages() == []          # failure: not cached
    assert ocr.available_languages() == ['eng', 'vie']
    assert ocr.available_languages() == ['eng', 'vie']
    assert len(calls) == 2                          # second success served from cache
    assert ocr.available_languages(refresh=True) == ['eng', 'vie'] and len(calls) == 3
    monkeypatch.setattr(ocr, '_LANGUAGE_TTL', 0.0)
    ocr.available_languages()
    assert len(calls) == 4                          # expired entries are refreshed
