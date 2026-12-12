from copy import deepcopy
import json
from pathlib import Path
import pytest
from app import ocr_runtime


def test_model_hash_and_library_drift_are_detected():
    expected=json.loads((Path(__file__).resolve().parents[1]/'app/ocr_runtime_manifest.json').read_text())
    for key in expected:
        actual=deepcopy(expected);actual[key]='changed'
        assert ocr_runtime.verify_metadata(actual,expected)==[key]
    assert ocr_runtime.verify_metadata(expected,expected)==[]


def test_enforced_drift_stops_before_database_import(tmp_path,monkeypatch):
    (tmp_path/'app').mkdir();(tmp_path/'app/ocr_runtime_manifest.json').write_text(json.dumps({'models':{'vie':'expected'}}))
    monkeypatch.setattr(ocr_runtime,'ROOT',tmp_path)
    monkeypatch.setattr(ocr_runtime,'runtime_metadata',lambda:{'models':{'vie':'different'}})
    monkeypatch.setenv('OCR_RUNTIME_ENFORCE','1');ocr_runtime.certified_runtime.cache_clear()
    try:
        with pytest.raises(RuntimeError,match='Uncertified OCR runtime: models'):ocr_runtime.certified_runtime()
    finally:ocr_runtime.certified_runtime.cache_clear()


def test_readiness_digest_includes_models_and_runtime_manifest(tmp_path,monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/'scripts'))
    from scripts import check_readiness
    for folder in ('app','static','scripts','tests','ocr_models'):(tmp_path/folder).mkdir()
    model=tmp_path/'ocr_models/vie.traineddata';model.write_bytes(b'old')
    manifest=tmp_path/'app/ocr_runtime_manifest.json';manifest.write_text('{}')
    monkeypatch.setattr(check_readiness,'ROOT',tmp_path)
    original=check_readiness.source_digest();model.write_bytes(b'new')
    changed=check_readiness.source_digest();assert changed!=original
    manifest.write_text('{"changed":true}')
    assert check_readiness.source_digest()!=changed


def test_model_argument_is_usable_by_real_windows_config_parser():
    import shlex,os
    from app.employee_roi_ocr import model_argument
    directory=Path(__file__).resolve().parents[1]/'ocr_models/employee'
    args=shlex.split('--tessdata-dir '+model_argument(directory),posix=os.name!='nt')
    assert len(args)==2 and Path(args[1]).resolve()==directory.resolve()
