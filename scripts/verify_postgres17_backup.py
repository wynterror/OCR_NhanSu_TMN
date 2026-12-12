"""Verify an existing host backup on a NEW Docker PostgreSQL 17 container.

Restores/migrates a private copy only, runs full pytest against another empty
private DB, stops that test container and retains its volume. Never rebuilds,
stops, migrates or writes the production app/database. Requires Docker CLI.
"""
from __future__ import annotations

from pathlib import Path
from uuid import uuid4
import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import time
from hashlib import sha256
from xml.etree import ElementTree as ET

import psycopg
from psycopg import sql
from sqlalchemy import URL, create_engine

from backup_deployment import ROOT, FLAGS, file_hash, native, verify_database, write_json
from cleanup_private_networks import remove_private_network


def private_probe_label_arguments(labels):
    """Override only host-specific Desktop metadata on PRIVATE test containers.

    Real Engine A/B proof: empty port labels request an ephemeral host binding;
    v2 [] yields no binding. Empty bind metadata leaves the explicit CLI mount.
    Production image/labels, internal ExposedPorts and provenance are unchanged.
    """
    arguments=[]
    for key in sorted(labels or {}):
        if key.startswith(('desktop.docker.io/binds/','desktop.docker.io/mounts/')):
            arguments+=['--label',key+'=']
        elif key.startswith('desktop.docker.io/ports/'):
            arguments+=['--label',key+'=[]']
        elif key=='desktop.docker.io/ports.scheme':
            arguments+=['--label',key+'=v2']
    return arguments


def same_docker_mount_source(actual,expected):
    source=actual.replace('\\','/').rstrip('/').lower()
    expected=str(expected).replace('\\','/').rstrip('/').lower()
    allowed={expected}
    if len(expected)>2 and expected[1:3]==':/':
        allowed.update('/'+prefix+'/'+expected[0]+expected[2:] for prefix in ('run/desktop/mnt/host','host_mnt'))
    return source in allowed


def rollback_boot_safety(candidate,network,storage,database_url):
    config=candidate['HostConfig']
    mounts=candidate['Mounts']
    configured_env=dict(x.split('=',1) for x in candidate['Config']['Env'])
    return {
        'not_started':not candidate['State']['Running'],
        'private_network':config['NetworkMode']==network,
        # Even HostPort='' means a potential ephemeral HOST binding, not exposure.
        'no_host_port_bindings':not config.get('PortBindings'),
        'readonly_rootfs':bool(config['ReadonlyRootfs']),
        'single_readonly_storage_mount':len(mounts)==1 and mounts[0]['Destination']=='/app/storage' and not mounts[0]['RW'],
        'backup_storage_source':len(mounts)==1 and same_docker_mount_source(mounts[0]['Source'],storage),
        'private_database_url':configured_env.get('DATABASE_URL')==database_url,
    }


def rollback_runtime_port_safety(container,internal_network):
    """Inspect actual running endpoints, not Docker Desktop's empty placeholders.

    Pre-start binding checks remain strict. On the measured Desktop Engine a
    running internal-only container gains HostConfig [{'HostIp':'','HostPort':''}]
    while NetworkSettings.Ports is {'8000/tcp': []}. No actual host endpoint is
    present. Explicit requests or any concrete runtime binding are still denied.
    """
    requested=container['HostConfig'].get('PortBindings') or {}
    actual=container['NetworkSettings'].get('Ports') or {}
    return {
        'internal_network':internal_network is True,
        'no_explicit_host_request':all(isinstance(bindings,list) and all(
            binding.get('HostIp','')=='' and binding.get('HostPort','')=='' for binding in bindings)
            for bindings in requested.values()),
        'no_actual_host_endpoint':all(bindings is None or bindings==[] for bindings in actual.values()),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup', type=Path, required=True)
    parser.add_argument('--rollback-image', help='Boot this verified local app image against the private restored/migrated DB only')
    parser.add_argument('--rollback-report',type=Path)
    args = parser.parse_args()
    docker = shutil.which('docker')
    if not docker:
        print('BLOCKED: Docker CLI unavailable. Run from an authorized terminal outside Codex.')
        return 2
    backup = args.backup.resolve()
    if not backup.is_relative_to((ROOT / '.cache').resolve()):
        parser.error('Use the private deployment backup under workspace .cache')
    manifest = json.loads((backup / 'manifest.json').read_text(encoding='utf-8'))
    if file_hash(backup / 'database.dump') != manifest['database_dump_sha256']:
        parser.error('Backup archive hash mismatch')
    marker = uuid4().hex
    run_root = ROOT / '.cache' / ('system-verification-' + marker)
    run_root.mkdir(parents=True, exist_ok=False)
    name = 'ocr-pg17-verify-' + marker
    volume = 'ocr_pg17_verify_' + marker
    password = secrets.token_urlsafe(30)
    env_file = run_root / 'docker-test.env'
    env_file.write_text('POSTGRES_USER=ocr_test\nPOSTGRES_DB=postgres\nPOSTGRES_PASSWORD=' + password + '\n', encoding='utf-8')
    report = {'production_writes': False, 'container': name, 'volume': volume,
              'private_container_created': False, 'private_container_stopped': False,
              'pg17_restore_passed': False, 'pg17_migration_passed': False}
    rollback_app = None
    rollback_network = None
    rollback_env = run_root / 'rollback-test.env'

    def cli(arguments, log_name):
        result = subprocess.run([docker, *arguments], cwd=ROOT, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, creationflags=FLAGS)
        if log_name:
            (run_root / log_name).write_bytes(result.stdout)
        if result.returncode:
            raise RuntimeError('Docker command failed; inspect private diagnostics: ' + log_name)
        return result.stdout.decode('utf-8').strip()

    try:
        cli(['version', '--format', '{{.Server.Version}}'], 'docker-version.log')
        db_ids = cli(['compose', 'ps', '-q', 'db'], 'source-db-id.log').splitlines()
        if len(db_ids) != 1:
            raise RuntimeError('Expected exactly one current Compose database container')
        report['source_db_container_id']=db_ids[0]
        # Reuse the exact locally installed database image; do not pull a moving tag.
        image = cli(['inspect', '--format', '{{.Image}}', db_ids[0]], 'source-image.log')
        if not image.startswith('sha256:'):
            raise RuntimeError('Unexpected database image identity')
        cli(['run', '-d', '--pull', 'never', '--name', name,
             '--label', 'ocr.private-verification=' + marker,
             '--env-file', str(env_file), '--publish', '127.0.0.1::5432',
             '--mount', 'type=volume,source=' + volume + ',target=/var/lib/postgresql/data', image], 'container-create.log')
        report['private_container_created'] = True
        bindings = json.loads(cli(['inspect', '--format', '{{json .NetworkSettings.Ports}}', name], 'private-ports.log'))
        binding = bindings['5432/tcp']
        if len(binding) != 1 or binding[0]['HostIp'] != '127.0.0.1':
            raise RuntimeError('Private PostgreSQL must publish localhost only')
        port = int(binding[0]['HostPort'])
        if port in (5432, 5433):
            raise RuntimeError('Refusing a standard/production database port')
        settings = dict(host='127.0.0.1', port=port, user='ocr_test', password=password, connect_timeout=1)
        deadline = time.monotonic() + 60
        while True:
            try:
                with psycopg.connect(dbname='postgres', **settings) as connection:
                    version, number, actual_port = connection.execute(
                        "SELECT version(), current_setting('server_version_num')::int, inet_server_port()").fetchone()
                    if number // 10000 != 17 or actual_port != 5432:
                        raise RuntimeError('Private target is not PostgreSQL 17 container')
                break
            except psycopg.OperationalError:
                if time.monotonic() >= deadline:
                    raise RuntimeError('Private PostgreSQL 17 readiness timeout') from None
                time.sleep(0.25)
        report['server_version'] = version
        restore_database = 'ocr_restore_' + marker
        pytest_database = 'ocr_test_' + marker
        with psycopg.connect(dbname='postgres', autocommit=True, **settings) as connection:
            for database in (restore_database, pytest_database):
                connection.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(database)))
        child_env = {**os.environ, 'PGHOST': '127.0.0.1', 'PGPORT': str(port),
                     'PGUSER': 'ocr_test', 'PGPASSWORD': password, 'PGDATABASE': restore_database,
                     'PGCLIENTENCODING': 'UTF8', 'PYTHONUTF8': '1'}
        native('pg_restore', ['--exit-on-error', '--single-transaction', '--no-owner', '--no-privileges',
                            '--dbname=' + restore_database, backup / 'database.dump'], run_root / 'restore.log', child_env)
        with psycopg.connect(dbname=restore_database, **settings) as connection:
            report['original_images_verified'] = verify_database(connection, manifest, backup)
        report['pg17_restore_passed'] = True
        restore_url = URL.create('postgresql+psycopg', username='ocr_test', password=password,
                                 host='127.0.0.1', port=port, database=restore_database)
        # Set isolation before importing app.db; never import it with production .env.
        os.environ['DATABASE_URL'] = restore_url.render_as_string(hide_password=False)
        sys.path.insert(0, str(ROOT))
        from app.db import Base
        from app.schema_migrations import initialize_schema
        test_engine = create_engine(restore_url)
        try:
            initialize_schema(test_engine, Base.metadata)
            initialize_schema(test_engine, Base.metadata)
            with psycopg.connect(dbname=restore_database, **settings) as connection:
                verify_database(connection, manifest, backup)
                active, revoked = connection.execute('SELECT count(*) FILTER (WHERE revoked_at IS NULL), count(*) FILTER (WHERE revoked_at IS NOT NULL) FROM documents').fetchone()
                if active != manifest['document_count'] - manifest.get('revoked_count', 0) or revoked != manifest.get('revoked_count', 0):
                    raise RuntimeError('Migration changed existing document lifecycle state')
                if connection.execute('SELECT count(*) FROM ocr_schema_migrations WHERE version=3').fetchone()[0] != 1:
                    raise RuntimeError('Employee grade migration missing')
                # This rollout must not infer grades for any pre-existing row.
                if not set(('cap_bac','grade_status','grade_source','matched_rule','mapping_version')) & set(manifest['columns']):
                    if connection.execute('SELECT count(*) FROM documents WHERE cap_bac IS NOT NULL OR grade_status IS NOT NULL OR grade_source IS NOT NULL OR matched_rule IS NOT NULL OR mapping_version IS NOT NULL').fetchone()[0]:
                        raise RuntimeError('Legacy grades were unexpectedly backfilled')
                    if connection.execute('SELECT count(*) FROM document_grade_events').fetchone()[0]:
                        raise RuntimeError('Migration unexpectedly created grade audit data')
                report['grade_expand_no_backfill_passed'] = True
                cols = ('so_quyet_dinh', 'chuc_vu_cu', 'chuc_vu_moi', 'ngay_ky', 'ngay_hieu_luc')
                types = dict(connection.execute("SELECT column_name,data_type FROM information_schema.columns WHERE table_schema='public' AND table_name='documents'"))
                if any(types.get(column) != ('date' if column.startswith('ngay_') else 'character varying') for column in cols):
                    raise RuntimeError('Appointment migration columns missing or incorrect')
                if connection.execute('SELECT count(*) FROM ocr_schema_migrations WHERE version=6').fetchone()[0] != 1:
                    raise RuntimeError('Appointment migration marker missing')
                expanded = set(cols) - set(manifest['columns'])
                if expanded:
                    predicates = [sql.SQL('{} IS NOT NULL').format(sql.Identifier(column)) for column in sorted(expanded)]
                    if connection.execute(sql.SQL('SELECT count(*) FROM documents WHERE ') + sql.SQL(' OR ').join(predicates)).fetchone()[0]:
                        raise RuntimeError('Appointment migration unexpectedly backfilled legacy data')
                report['appointment_expand_no_backfill_passed'] = True
                # Migration 7 (Kiêm nhiệm): two nullable columns, no backfill, no reclassification.
                if types.get('chuc_vu_kiem_nhiem') != 'character varying' or types.get('cong_trinh_kiem_nhiem') != 'text':
                    raise RuntimeError('Concurrent-appointment migration columns missing or incorrect')
                if connection.execute('SELECT count(*) FROM ocr_schema_migrations WHERE version=7').fetchone()[0] != 1:
                    raise RuntimeError('Concurrent-appointment migration marker missing')
                if not {'chuc_vu_kiem_nhiem', 'cong_trinh_kiem_nhiem'} & set(manifest['columns']):
                    if connection.execute("SELECT count(*) FROM documents WHERE chuc_vu_kiem_nhiem IS NOT NULL OR cong_trinh_kiem_nhiem IS NOT NULL OR document_type = 'CONCURRENT_APPOINTMENT_DECISION'").fetchone()[0]:
                        raise RuntimeError('Concurrent-appointment migration backfilled or reclassified legacy data')
                report['concurrent_expand_no_backfill_passed'] = True
                # Migration 8: Kiêm nhiệm email, nullable, never backfilled.
                if types.get('email') != 'character varying' or connection.execute('SELECT count(*) FROM ocr_schema_migrations WHERE version=8').fetchone()[0] != 1:
                    raise RuntimeError('Email migration missing or incorrect')
                if 'email' not in manifest['columns'] and connection.execute('SELECT count(*) FROM documents WHERE email IS NOT NULL').fetchone()[0]:
                    raise RuntimeError('Email migration backfilled legacy data')
                report['email_expand_no_backfill_passed'] = True
                # Migration 9: export marks start empty; no record counts as exported.
                if types.get('exported_at') != 'timestamp with time zone' or types.get('export_batch_id') != 'uuid' \
                        or connection.execute('SELECT count(*) FROM ocr_schema_migrations WHERE version=9').fetchone()[0] != 1:
                    raise RuntimeError('Export-mark migration missing or incorrect')
                if 'exported_at' not in manifest['columns'] and connection.execute('SELECT count(*) FROM documents WHERE exported_at IS NOT NULL OR export_batch_id IS NOT NULL').fetchone()[0]:
                    raise RuntimeError('Export-mark migration backfilled legacy data')
                report['export_mark_expand_no_backfill_passed'] = True
                # Migration 10: Nhân viên mới biography, nullable, never backfilled.
                if types.get('ngay_sinh') != 'date' or types.get('ngay_bat_dau_cong_tac') != 'date' \
                        or types.get('chuyen_nganh') != 'character varying' or types.get('kinh_nghiem') != 'character varying' \
                        or connection.execute('SELECT count(*) FROM ocr_schema_migrations WHERE version=10').fetchone()[0] != 1:
                    raise RuntimeError('Employee-profile migration missing or incorrect')
                if 'ngay_sinh' not in manifest['columns'] and connection.execute('SELECT count(*) FROM documents WHERE ngay_sinh IS NOT NULL OR chuyen_nganh IS NOT NULL OR kinh_nghiem IS NOT NULL OR ngay_bat_dau_cong_tac IS NOT NULL').fetchone()[0]:
                    raise RuntimeError('Employee-profile migration backfilled legacy data')
                report['employee_profile_expand_no_backfill_passed'] = True
                # Migration 11: immutable export snapshots; any stored file must match its SHA-256.
                if connection.execute('SELECT count(*) FROM ocr_schema_migrations WHERE version=11').fetchone()[0] != 1 \
                        or connection.execute("SELECT count(*) FROM pg_trigger WHERE tgname='ocr_export_snapshot_immutable' AND NOT tgisinternal").fetchone()[0] != 1:
                    raise RuntimeError('Export-snapshot migration missing or incorrect')
                if connection.execute("SELECT count(*) FROM document_export_batches WHERE workbook IS NOT NULL AND (workbook_sha256 IS NULL OR encode(sha256(workbook),'hex') <> workbook_sha256)").fetchone()[0]:
                    raise RuntimeError('Export snapshot does not match its checksum')
                report['export_snapshot_migration_passed'] = True
                # Migration 12: field supplement audit table (new, empty for restored data).
                if connection.execute('SELECT count(*) FROM ocr_schema_migrations WHERE version=12').fetchone()[0] != 1 \
                        or connection.execute("SELECT to_regclass('public.document_field_events') IS NOT NULL").fetchone()[0] is not True:
                    raise RuntimeError('Field-supplement audit migration missing')
                report['field_supplement_migration_passed'] = True
            report['pg17_migration_passed'] = True
        finally:
            test_engine.dispose()
        if args.rollback_image:
            if not args.rollback_image.startswith('ocr-quyet-dinh:before-revocation-'):
                raise RuntimeError('Unexpected local rollback image reference')
            if not args.rollback_report or not args.rollback_report.resolve().is_relative_to((ROOT/'.cache').resolve()):
                raise RuntimeError('Verified rollback report required')
            rollback=json.loads(args.rollback_report.read_text(encoding='utf-8-sig'))
            rollback_image=json.loads(cli(['image','inspect','--format','{{json .}}',args.rollback_image],None))
            if (rollback.get('rollback_verified') is not True or rollback_image['Id']!=rollback['rollback_image_id'] or
                rollback_image['Config']['Labels'].get('ocr.rollback.source-container')!=rollback['source_container_id']):
                raise RuntimeError('Rollback image identity/provenance changed')
            rollback_network='ocr_rollback_network_'+marker
            cli(['network','create','--internal',rollback_network], 'rollback-network.log')
            network=json.loads(cli(['network','inspect','--format','{{json .}}',rollback_network],None))
            if network.get('Internal') is not True:
                raise RuntimeError('Private rollback network is not internal')
            cli(['network','connect','--alias','restore-db',rollback_network,name], 'rollback-network-connect.log')
            rollback_url=restore_url.set(host='restore-db',port=5432)
            rollback_env.write_text('DATABASE_URL='+rollback_url.render_as_string(hide_password=False)+'\nSTORAGE_DIR=/app/storage\n',encoding='utf-8')
            rollback_app='ocr-rollback-boot-'+marker
            cli(['create','--pull','never','--name',rollback_app,'--network',rollback_network,
                 '--label','ocr.private-rollback-boot='+marker,'--read-only','--cap-drop','ALL',
                 '--label','com.docker.compose.project=ocr-private-'+marker,
                 '--label','com.docker.compose.service=rollback-test',
                 '--security-opt','no-new-privileges','--pids-limit','128','--memory','512m',
                 '--tmpfs','/tmp:rw,nosuid,noexec,size=64m','--env-file',str(rollback_env),
                 '--mount','type=bind,source='+str(backup/'storage')+',target=/app/storage,readonly',
                 *private_probe_label_arguments(rollback_image['Config'].get('Labels')),
                 args.rollback_image], 'rollback-app-create.log')
            # No published ports, production networks, DB or storage mounts.
            candidate=json.loads(cli(['container','inspect','--format','{{json .}}',rollback_app],None))
            report['rollback_requested_storage']=str(backup/'storage')
            report['rollback_boot_safety']=rollback_boot_safety(candidate,rollback_network,backup/'storage',rollback_url.render_as_string(hide_password=False))
            if not all(report['rollback_boot_safety'].values()):
                raise RuntimeError('Unsafe private rollback boot configuration')
            cli(['start',rollback_app],'rollback-app-start.log')
            running=json.loads(cli(['container','inspect','--format','{{json .}}',rollback_app],None))
            report['rollback_runtime_port_safety']=rollback_runtime_port_safety(running,network['Internal'])
            report['rollback_docker_port_output_empty']=not cli(['port',rollback_app],'rollback-published-ports.log')
            if not all(report['rollback_runtime_port_safety'].values()) or not report['rollback_docker_port_output_empty']:
                raise RuntimeError('Private rollback app unexpectedly publishes a port')
            smoke=("import hashlib,json,urllib.request;u='http://127.0.0.1:8000';"
                   "h=json.load(urllib.request.urlopen(u+'/api/health',timeout=3));"
                   "d=json.load(urllib.request.urlopen(u+'/api/documents?limit=1000&state=all',timeout=3));"
                   "rows=d['documents'];"
                   "parts=[r['id']+':'+hashlib.sha256(urllib.request.urlopen(u+'/api/documents/'+r['id']+'/image',timeout=3).read()).hexdigest() for r in rows];"
                   "digest=hashlib.sha256(('\\n'.join(sorted(parts))).encode()).hexdigest();"
                   "print(json.dumps({'health':h,'document_count':len(rows),'images_digest':digest}))")
            deadline=time.monotonic()+60
            while True:
                result=subprocess.run([docker,'exec',rollback_app,'python','-c',smoke],stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=FLAGS,timeout=30)
                if result.returncode==0:
                    boot=json.loads(result.stdout)
                    break
                if time.monotonic()>=deadline:
                    raise RuntimeError('Rollback app did not become ready on private copy')
                time.sleep(0.5)
            with psycopg.connect(dbname=restore_database,**settings) as connection:
                verify_database(connection,manifest,backup)
                expected=sha256(('\n'.join(sorted(str(i)+':'+s for i,s in connection.execute('SELECT id,sha256 FROM documents')))).encode()).hexdigest()
            if boot['health'].get('database')!='postgresql:ok' or boot['document_count']!=manifest['document_count'] or boot['images_digest']!=expected:
                raise RuntimeError('Private rollback application data/image smoke failed')
            report.update(rollback_boot_passed=True,rollback_app=rollback_app,rollback_network=rollback_network,
                          rollback_image=args.rollback_image,rollback_image_id=rollback_image['Id'],rollback_documents_verified=boot['document_count'],rollback_images_verified=True)
        pytest_url = restore_url.set(database=pytest_database)
        child_env.update(DATABASE_URL=pytest_url.render_as_string(hide_password=False),
            OCR_TEST_DATABASE_URL=pytest_url.render_as_string(hide_password=False),
            OCR_TEST_RUN_ID=marker, OCR_TEST_SERVER_PORT='5432', STORAGE_DIR=str(run_root / 'images'))
        with (run_root / 'pytest.log').open('wb') as log:
            result = subprocess.run([sys.executable, '-m', 'pytest', '-q', '--tb=short',
                '--basetemp=' + str(run_root / 'pytest-tmp'), '--junitxml=' + str(run_root / 'pytest.xml')],
                cwd=ROOT, env=child_env, stdout=log, stderr=subprocess.STDOUT, creationflags=FLAGS)
        report['pytest_exit_code'] = result.returncode
        if (run_root / 'pytest.xml').is_file():
            suites = ET.parse(run_root / 'pytest.xml').getroot().findall('testsuite')
            for key in ('tests', 'failures', 'errors', 'skipped'):
                report[key] = sum(int(suite.get(key, '0')) for suite in suites)
        if result.returncode or report.get('skipped', 1):
            raise RuntimeError('PostgreSQL 17 pytest did not fully pass')
        manifest['restore_postgresql17'] = {'passed': True, 'server_version': version,
            'migration_passed': True, 'pytest_passed': report['tests'], 'private_report': str(run_root.relative_to(ROOT))}
        manifest['backup_complete'] = True
        write_json(backup / 'manifest.json', manifest)
    except Exception as error:
        report['error_type'] = type(error).__name__
        if isinstance(error, RuntimeError):
            report['error_stage'] = str(error)
    finally:
        env_file.unlink(missing_ok=True)
        rollback_env.unlink(missing_ok=True)
        if rollback_app:
            try:
                cli(['stop','--time','10',rollback_app], 'rollback-app-stop.log')
                report['private_rollback_app_stopped']=True
            except RuntimeError:
                report['private_rollback_app_stop_failed']=True
        if report['private_container_created']:
            try:
                cli(['stop', '--time', '20', name], 'container-stop.log')
                report['private_container_stopped'] = True
            except RuntimeError:
                report['private_container_stop_failed'] = True
        if rollback_network:
            # Stopped probe containers stay for audit, but the network must go:
            # leftover private networks exhaust Docker's address pools.
            report['private_network_removed'] = remove_private_network(
                lambda arguments: cli(arguments, 'rollback-network-remove.log'), rollback_network)
        write_json(run_root / 'summary.json', report)
    print('Private verification report:', run_root.relative_to(ROOT))
    print(json.dumps(report, indent=2))
    return 0 if report.get('pytest_exit_code') == 0 and report['private_container_stopped'] and not report.get('private_rollback_app_stop_failed') and not report.get('error_type') else 2


if __name__ == '__main__':
    raise SystemExit(main())
