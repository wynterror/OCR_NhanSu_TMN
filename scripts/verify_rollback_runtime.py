"""Check actual UID/GID in isolated probes; never starts the app command.

Production container is inspected and /proc/1/status is read only. Probe command
is a fixed Python identity print, with no mounts/network/capabilities. Retain
stopped probes and local rollback image. Never output Config.Env or raw stderr.
"""
from pathlib import Path
from uuid import uuid4
import argparse
import json
import shutil
import subprocess

from backup_deployment import ROOT,FLAGS,write_json


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rollback-report',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    for path in (args.rollback_report,args.report):
        if not path.resolve().is_relative_to((ROOT/'.cache').resolve()):
            parser.error('Expected private workspace path')
    rollback=json.loads(args.rollback_report.read_text(encoding='utf-8-sig'))
    if rollback.get('rollback_verified') is not True:
        parser.error('Verified snapshot required')
    docker=shutil.which('docker')
    report={'passed':False,'production_record_writes':False,'environment_values_omitted':True}
    probes=[]
    def cli(arguments):
        result=subprocess.run([docker,*arguments],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                              timeout=60,creationflags=FLAGS)
        if result.returncode:
            raise RuntimeError('Docker runtime verification failed')
        return result.stdout.decode('utf-8').strip()
    def inspect(kind,reference):
        return json.loads(cli([kind,'inspect','--format','{{json .}}',reference]))
    try:
        source=inspect('container',rollback['source_container_id'])
        image=inspect('image',rollback['rollback_tag'])
        if (not source['State']['Running'] or source['Image']!=rollback['source_runtime_image_id'] or
            image['Id']!=rollback['rollback_image_id'] or
            image['Config']['Labels'].get('ocr.rollback.source-container')!=source['Id'] or
            sorted(source['Config']['Env'])!=sorted(image['Config']['Env'])):
            raise RuntimeError('Rollback identity/source/environment changed')
        # Read actual application PID1 effective IDs, not an assumed image default.
        program="import json;d=dict(l.split(':',1) for l in open('/proc/1/status') if ':' in l);print(json.dumps({'uid':int(d['Uid'].split()[1]),'gid':int(d['Gid'].split()[1]),'groups':sorted(map(int,d['Groups'].split()))}))"
        original=json.loads(cli(['exec',source['Id'],'python','-c',program]))
        probe_program="import json,os;print(json.dumps({'uid':os.geteuid(),'gid':os.getegid(),'groups':sorted(os.getgroups())}))"
        identities=[]
        effective_users=[]
        for use_source_user in (False,True):
            name='ocr-user-probe-'+uuid4().hex
            command=['create','--name',name,'--network','none','--read-only','--cap-drop','ALL',
                     '--security-opt','no-new-privileges','--pids-limit','32','--memory','96m',
                     '--label','com.docker.compose.project='+name,'--label','com.docker.compose.service=identity-probe',
                     '--entrypoint','python','--label','ocr.private-user-probe=true']
            if use_source_user:
                # --user= survives PS/native empty-argument conventions; no blanket
                # null/empty normalization is added to the production guard.
                command+=['--user='+source['Config']['User']]
            command+=[rollback['rollback_tag'],'-c',probe_program]
            probe_id=cli(command)
            probes.append(probe_id)
            probe=inspect('container',probe_id)
            host=probe['HostConfig']
            if (probe['Image']!=image['Id'] or probe['State']['Running'] or probe['Mounts'] or
                host['NetworkMode']!='none' or not host['ReadonlyRootfs'] or host['Privileged'] or
                probe['Config']['Entrypoint']!=['python'] or probe['Config']['Cmd']!=['-c',probe_program]):
                raise RuntimeError('Unsafe identity probe configuration')
            identity=json.loads(cli(['start','--attach',probe_id]))
            after=inspect('container',probe_id)
            if after['State']['Running'] or after['State']['ExitCode']!=0:
                raise RuntimeError('Identity probe did not exit cleanly')
            identities.append(identity)
            effective_users.append(after['Config']['User'])
        if any(identity!=original for identity in identities):
            raise RuntimeError('Actual effective UID/GID differs from source app')
        report.update(passed=True,source_container_id=source['Id'],rollback_tag=rollback['rollback_tag'],
            rollback_image_id=image['Id'],actual_source_identity=original,probe_identities=identities,
            probe_config_users=effective_users,source_config_user=source['Config']['User'],
            image_config_user=image['Config'].get('User'),effective_user_verified=True,
            source_label_matches=True,environment_matches=True,probe_ids=probes)
    except Exception as error:
        report['error_type']=type(error).__name__
    finally:
        for identifier in probes:
            try:
                if inspect('container',identifier)['State']['Running']:
                    cli(['stop','--time','3',identifier])
            except Exception:
                report.update(passed=False,probe_cleanup_needs_review=True)
        write_json(args.report,report)
    print(json.dumps(report,indent=2))
    return 0 if report['passed'] else 2


if __name__=='__main__':
    raise SystemExit(main())
