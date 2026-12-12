"""Validate private Linux acceptance against exact image/source/READY evidence."""
from pathlib import Path
import argparse,json,re,shutil,subprocess
from check_readiness import ROOT,source_digest,private_path,load
from verify_candidate_runtime import package_digest


def validate_proof(proof,ready,current_digest,current_package):
    required=('passed','private_database_verified','real_linux_ocr','private_api_lifecycle_duplicate_passed',
        'originals_preserved','employee_crop_passed','excel_three_sheets_passed','private_app_stopped','private_database_stopped','package_source_verified',
        'grade_confirmation_audit_passed','grade_manual_override_preserved','private_api_permanent_delete_passed',
        'private_api_bulk_delete_passed','real_appointment_samples_passed','appointment_workbook_passed')
    if any(proof.get(k) is not True for k in required) or proof.get('production_writes') is not False:
        raise RuntimeError('Private Linux API acceptance is incomplete')
    if ready.get('status')!='READY' or proof.get('source_code_sha256')!=current_digest or ready.get('source_code_sha256')!=current_digest:
        raise RuntimeError('Candidate/READY source differs; reverify before deployment')
    if proof.get('package_sha256')!=current_package:
        raise RuntimeError('Packaged application/model bytes differ from private acceptance')
    if not re.fullmatch(r'sha256:[a-f0-9]{64}',proof.get('candidate_image_id','')):
        raise RuntimeError('Invalid candidate image identity')
    return proof['candidate_image_id']


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--report',required=True);parser.add_argument('--readiness',required=True);args=parser.parse_args()
    try:
        image=validate_proof(load(args.report),load(args.readiness),source_digest(),package_digest(ROOT))
        result=subprocess.run([shutil.which('docker'),'image','inspect','--format','{{.Id}}',image],capture_output=True,timeout=15)
        if result.returncode or result.stdout.decode().strip()!=image:raise RuntimeError('Verified candidate image is unavailable')
        print(json.dumps({'passed':True,'candidate_image_id':image,'production_writes':False}));return 0
    except Exception as error:
        print(json.dumps({'passed':False,'error_type':type(error).__name__}));return 2


if __name__=='__main__':raise SystemExit(main())
