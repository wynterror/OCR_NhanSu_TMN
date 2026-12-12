from copy import deepcopy
from pathlib import Path
import pytest


def evidence():
    proof={k:True for k in ('passed','private_database_verified','real_linux_ocr','private_api_lifecycle_duplicate_passed','originals_preserved','employee_crop_passed','excel_three_sheets_passed','private_app_stopped','private_database_stopped','package_source_verified','grade_confirmation_audit_passed','grade_manual_override_preserved','private_api_permanent_delete_passed','private_api_bulk_delete_passed')}
    proof.update(production_writes=False,source_code_sha256='source',package_sha256='package',candidate_image_id='sha256:'+'a'*64)
    proof.update(real_appointment_samples_passed=True,appointment_workbook_passed=True)
    return proof,{'status':'READY','source_code_sha256':'source'}


def checker(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/'scripts'))
    from check_candidate_proof import validate_proof
    return validate_proof


def test_candidate_must_pass_private_acceptance_without_production_writes(monkeypatch):
    verify=checker(monkeypatch);proof,ready=evidence()
    assert verify(proof,ready,'source','package')==proof['candidate_image_id']
    for key in ('passed','private_database_stopped','private_api_lifecycle_duplicate_passed','grade_confirmation_audit_passed','grade_manual_override_preserved','private_api_permanent_delete_passed','private_api_bulk_delete_passed','real_appointment_samples_passed','appointment_workbook_passed'):
        invalid=deepcopy(proof);invalid[key]=False
        with pytest.raises(RuntimeError):verify(invalid,ready,'source','package')
    proof['production_writes']=True
    with pytest.raises(RuntimeError):verify(proof,ready,'source','package')


def test_candidate_source_and_identity_are_immutable(monkeypatch):
    verify=checker(monkeypatch);proof,ready=evidence()
    with pytest.raises(RuntimeError):verify(proof,ready,'changed','package')
    with pytest.raises(RuntimeError):verify(proof,ready,'source','changed-package')
    proof['candidate_image_id']='moving-tag'
    with pytest.raises(RuntimeError):verify(proof,ready,'source','package')
