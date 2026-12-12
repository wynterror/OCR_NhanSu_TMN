"""Remove ONLY our stopped disposable probes mislabelled as production app.

Never --force/--volumes, never current app/DB or other containers. Preserve image,
volumes, bind source files and a sanitized immutable audit of every removed probe.
"""
from pathlib import Path
from uuid import uuid4
import json
import shutil
import subprocess

from backup_deployment import ROOT,FLAGS,write_json


def main():
    docker=shutil.which('docker')
    def cli(args):
        result=subprocess.run([docker,*args],cwd=ROOT,capture_output=True,timeout=30,creationflags=FLAGS)
        if result.returncode:raise RuntimeError('Private probe cleanup command failed')
        return result.stdout.decode('utf-8').strip()
    def inspect(identifier):return json.loads(cli(['container','inspect','--format','{{json .}}',identifier]))
    app=cli(['compose','ps','-q','app']);db=cli(['compose','ps','-q','db'])
    source=inspect(app);project=source['Config']['Labels']['com.docker.compose.project']
    path=ROOT/'.cache'/('compose-probe-cleanup-'+uuid4().hex+'.json')
    report={'passed':False,'production_container_removed':False,'volumes_removed':False,'images_removed':False,'probes':[]}
    write_json(path,report)
    try:
        ids=cli(['container','ls','-aq','--no-trunc','--filter','label=com.docker.compose.project='+project,'--filter','label=com.docker.compose.service=app']).splitlines()
        for identifier in ids:
            if identifier in (app,db):continue
            c=inspect(identifier);name=c['Name'].lstrip('/');labels=c['Config'].get('Labels') or {}
            owned=(name.startswith('ocr-rollback-probe-') and bool(labels.get('ocr.rollback.probe-for'))) or (
                name.startswith('ocr-user-probe-') and labels.get('ocr.private-user-probe')=='true') or (
                name.startswith('ocr-desktop-metadata-probe-') and labels.get('ocr.private-metadata-probe')=='true')
            if not owned:raise RuntimeError('Unknown container in production app scope; manual review required')
            if c['State']['Running'] or c['State']['Paused'] or c['State']['Status'] not in ('created','exited'):
                raise RuntimeError('Private probe is not safely stopped')
            if any(m['Type']=='volume' or m.get('RW') for m in c['Mounts']):
                raise RuntimeError('Probe has a writable/volume mount; manual review required')
            record={'id':identifier,'name':name,'state':c['State']['Status'],'image_id':c['Image'],'mounts_readonly':True,'removed':False}
            report['probes'].append(record);write_json(path,report)
            cli(['container','rm',identifier]) # only this inspected probe; NO -v/-f
            record['removed']=True;write_json(path,report)
        if cli(['compose','ps','-q','app'])!=app or cli(['compose','ps','-q','db'])!=db:
            raise RuntimeError('Production runtime changed during probe cleanup')
        report['passed']=True
    except Exception as error:
        report['error_type']=type(error).__name__
        if isinstance(error,RuntimeError):report['error_stage']=str(error)
    write_json(path,report)
    print(json.dumps({'passed':report['passed'],'removed_private_probes':sum(x['removed'] for x in report['probes']),'report':str(path.relative_to(ROOT))},indent=2))
    return 0 if report['passed'] else 2


if __name__=='__main__':raise SystemExit(main())
