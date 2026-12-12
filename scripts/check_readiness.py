"""Create/revalidate READY evidence; never deploy or modify production records."""
from pathlib import Path
from hashlib import sha256
from datetime import datetime,timezone
import argparse
import json
import shutil
import subprocess

from backup_deployment import ROOT,FLAGS,file_hash,write_json
from check_deployment import check


def source_digest():
    digest=sha256()
    paths=[ROOT/name for name in ('Dockerfile','docker-compose.yml','requirements.txt')]
    paths+=list((ROOT/'app').rglob('*.py'))+list((ROOT/'static').rglob('*'))
    paths+=list((ROOT/'app').rglob('*.json'))
    paths+=list((ROOT/'ocr_models').rglob('*'))
    paths += [p for folder in ('scripts','tests') for p in (ROOT/folder).iterdir() if p.suffix in ('.py','.ps1','.cjs')]
    for path in sorted((p for p in paths if p.is_file()),key=lambda p:p.relative_to(ROOT).as_posix()):
        digest.update(path.relative_to(ROOT).as_posix().encode()+b'\0'+file_hash(path).encode()+b'\n')
    return digest.hexdigest()


def private_path(value):
    path=(ROOT/Path(value)).resolve()
    if not path.is_relative_to((ROOT/'.cache').resolve()):
        raise RuntimeError('Evidence path outside private workspace')
    return path


def load(path):
    return json.loads(private_path(path).read_text(encoding='utf-8-sig'))


def validate(backup,rollback_report,runtime_report):
    backup=private_path(backup)
    rollback=load(rollback_report);runtime=load(runtime_report)
    docker=shutil.which('docker')
    if not docker:
        raise RuntimeError('Docker unavailable')
    def cli(arguments):
        result=subprocess.run([docker,*arguments],cwd=ROOT,capture_output=True,timeout=30,creationflags=FLAGS)
        if result.returncode:
            raise RuntimeError('Docker readiness inspection failed')
        return result.stdout.decode('utf-8').strip()
    def inspect(kind,reference):
        return json.loads(cli([kind,'inspect','--format','{{json .}}',reference]))
    if rollback.get('rollback_verified') is not True or runtime.get('passed') is not True or runtime.get('effective_user_verified') is not True:
        raise RuntimeError('Rollback snapshot/runtime proof missing')
    source=inspect('container',rollback['source_container_id'])
    image=inspect('image',rollback['rollback_tag'])
    current_app=cli(['compose','ps','-q','app'])
    project=source['Config']['Labels']['com.docker.compose.project']
    scoped=cli(['container','ls','-aq','--no-trunc','--filter','label=com.docker.compose.project='+project,'--filter','label=com.docker.compose.service=app']).splitlines()
    if scoped!=[current_app]:
        raise RuntimeError('Production Compose app scope contains extra containers; inspect/clean private probes first')
    if current_app!=source['Id'] or not source['State']['Running'] or source['State']['Paused'] or source['Image']!=rollback['source_runtime_image_id']:
        raise RuntimeError('Source app changed since rollback verification')
    if image['Id']!=rollback['rollback_image_id'] or runtime['rollback_image_id']!=image['Id'] or runtime['source_container_id']!=source['Id'] or image['Config']['Labels'].get('ocr.rollback.source-container')!=source['Id']:
        raise RuntimeError('Rollback image ID/provenance changed')
    if sorted(source['Config']['Env'])!=sorted(image['Config']['Env']):
        raise RuntimeError('Rollback environment differs')
    evidence=load(str(private_path(rollback['metadata_directory'])/'rollback-verification.private.json'))
    if evidence.get('passed') is not True or evidence['inspected_image_id']!=image['Id'] or evidence['commit_returned_id']!=image['Id']:
        raise RuntimeError('Rollback commit ID evidence differs')
    proof=evidence.get('effective_container_proof',{})
    config=image['Config']
    if proof.get('passed'):
        probe=inspect('container',proof['probe_id'])
        if probe['State']['Running'] or probe['State']['Status']!='created' or probe['Image']!=image['Id'] or probe['Config']['Image']!=rollback['rollback_tag']:
            raise RuntimeError('Effective-config probe identity/state changed')
        config=probe['Config']
    for key in ('Cmd','Entrypoint','WorkingDir','User','ExposedPorts','Volumes','StopSignal','Healthcheck'):
        if source['Config'].get(key)!=config.get(key):
            raise RuntimeError('Effective startup configuration changed')
    if sorted(source['Config']['Env'])!=sorted(config['Env']):
        raise RuntimeError('Effective probe environment changed')
    before=check(backup,'before','http://127.0.0.1:8001')
    manifest=load(backup/'manifest.json')
    verification=load(str(private_path(manifest['restore_postgresql17']['private_report'])/'summary.json'))
    if not (verification.get('rollback_boot_passed') and verification.get('private_rollback_app_stopped') and verification.get('private_container_stopped')):
        raise RuntimeError('Private rollback boot/cleanup has not passed')
    if verification['rollback_image_id']!=image['Id']:
        raise RuntimeError('Private boot used a different rollback image')
    db_id=cli(['compose','ps','-q','db'])
    db=inspect('container',db_id)
    if db_id!=verification['source_db_container_id'] or db['State'].get('Health',{}).get('Status')!='healthy':
        raise RuntimeError('Production DB runtime changed/not Healthy')
    return dict(status='READY',deployment_success=False,production_deployed=False,
        checked_at=datetime.now(timezone.utc).isoformat(),backup=str(backup.relative_to(ROOT)),
        rollback_report=str(private_path(rollback_report).relative_to(ROOT)),runtime_report=str(private_path(runtime_report).relative_to(ROOT)),
        rollback_verified=True,effective_user_verified=True,private_rollback_boot_passed=True,backup_verified=True,
        postgres17_restore_migration_passed=True,source_container_id=source['Id'],source_runtime_image_id=source['Image'],
        db_container_id=db_id,rollback_image=rollback['rollback_tag'],rollback_image_id=image['Id'],
        document_count=before['original_documents_preserved'],file_count=before['original_files_preserved'],
        backup_dump_sha256=manifest['database_dump_sha256'],source_code_sha256=source_digest(),
        pytest={k:verification.get(k) for k in ('tests','failures','errors','skipped')},
        environment_values_omitted=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path)
    parser.add_argument('--backup',type=Path)
    parser.add_argument('--rollback-report',type=Path)
    parser.add_argument('--runtime-report',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    try:
        prior=load(args.report) if args.report else None
        if prior:
            if prior.get('status')!='READY':
                raise RuntimeError('Readiness report not READY')
            result=validate(prior['backup'],prior['rollback_report'],prior['runtime_report'])
            for key in ('source_container_id','source_runtime_image_id','db_container_id','rollback_image_id','backup_dump_sha256','source_code_sha256'):
                if result[key]!=prior[key]:
                    raise RuntimeError('Readiness evidence is stale; prepare again')
        else:
            if not all((args.backup,args.rollback_report,args.runtime_report,args.output)):
                parser.error('Provide --report or all preparation arguments')
            result=validate(args.backup,args.rollback_report,args.runtime_report)
            output=private_path(args.output)
            with output.open('x',encoding='utf-8') as target:
                json.dump(result,target,ensure_ascii=False,indent=2)
        print(json.dumps(result,indent=2))
        return 0
    except Exception as error:
        result={'status':'NOT_READY','error_type':type(error).__name__}
        if isinstance(error,RuntimeError):result['error_stage']=str(error)
        print(json.dumps(result,indent=2))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
