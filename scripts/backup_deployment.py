"""Read-only deployment backup; secrets/data remain in Git-ignored .cache.

Dump a shared PostgreSQL snapshot, copy original files and restore the dump
into a NEW local PostgreSQL cluster. Never restores/migrates the source DB.
Native utility version is recorded; PG18 restore does not prove PG17 migration.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time
import urllib.request

import psycopg
from psycopg import sql
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
PG_BIN = Path(os.environ.get('OCR_POSTGRES_BIN', r'C:\Program Files\PostgreSQL\18\bin'))
FLAGS = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')


def file_hash(path):
    digest = sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def source_settings():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    if './storage:/app/storage' not in compose:
        raise RuntimeError('Unexpected storage binding; inspect runtime before backup')
    private = dotenv_values(ROOT / '.env') if (ROOT / '.env').is_file() else {}
    def setting(name):
        match = re.search(r'\$\{' + re.escape(name) + r':-([^}]+)\}', compose)
        return os.environ.get(name) or private.get(name) or (match.group(1) if match else None)
    return dict(host='127.0.0.1', port=int(setting('POSTGRES_PORT')),
                dbname=setting('POSTGRES_DB'), user=setting('POSTGRES_USER'),
                password=setting('POSTGRES_PASSWORD'), connect_timeout=5)


def native(name, arguments, log, env=None):
    executable = PG_BIN / (name + ('.exe' if os.name == 'nt' else ''))
    result = subprocess.run([str(executable), *map(str, arguments)], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            creationflags=FLAGS)
    log.write_bytes(result.stdout)
    if result.returncode:
        raise RuntimeError(f'{name} failed; inspect private diagnostics')
    return result.stdout.decode('utf-8', errors='replace').strip()


def fingerprint(connection, columns, exclude_ids=()):
    # Canonicalize JSON in memory. Never write personnel rows to a diagnostic log.
    digest = sha256()
    count = 0
    for (row,) in connection.execute('SELECT to_jsonb(d) FROM documents d ORDER BY id'):
        if str(row['id']) in exclude_ids:
            continue
        selected = {key: row[key] for key in columns}
        digest.update(json.dumps(selected, sort_keys=True, ensure_ascii=False,
                                 separators=(',', ':')).encode('utf-8') + b'\n')
        count += 1
    return count, digest.hexdigest()


def audit_fingerprint(connection, exclude_ids=(), *, grade=False):
    digest, count = sha256(), 0
    table = 'document_grade_events' if grade else 'document_lifecycle_events'
    if not connection.execute('SELECT to_regclass(%s)', ('public.' + table,)).fetchone()[0]:
        return 0, digest.hexdigest()
    for (row,) in connection.execute(sql.SQL('SELECT to_jsonb(e) FROM {} e ORDER BY id').format(sql.Identifier(table))):
        if str(row['document_id']) in exclude_ids:
            continue
        digest.update(json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode('utf-8') + b'\n')
        count += 1
    return count, digest.hexdigest()


def verify_database(connection, manifest, backup_root):
    connection.execute("SET TIME ZONE 'UTC'")
    actual = fingerprint(connection, manifest['columns'])
    if actual != (manifest['document_count'], manifest['documents_sha256']):
        raise RuntimeError('Restored document data differs from the backup snapshot')
    if 'audit_count' in manifest and audit_fingerprint(connection) != (manifest['audit_count'], manifest['audit_sha256']):
        raise RuntimeError('Restored lifecycle audit differs from the backup snapshot')
    if 'grade_audit_count' in manifest and audit_fingerprint(connection, grade=True) != (manifest['grade_audit_count'], manifest['grade_audit_sha256']):
        raise RuntimeError('Restored grade audit differs from the backup snapshot')
    checked = 0
    for path, expected in connection.execute('SELECT image_path, sha256 FROM documents'):
        root = (backup_root / 'storage').resolve()
        image = (root / path).resolve()
        if not image.is_relative_to(root) or not image.is_file() or file_hash(image) != expected:
            raise RuntimeError('Restored document has a missing or mismatched original')
        checked += 1
    return checked


def verify_restore_native(backup_root, manifest):
    run_root = backup_root / 'restore-native'
    run_root.mkdir(exist_ok=False)
    cluster = run_root / 'pgdata'
    password = secrets.token_urlsafe(30)
    password_file = run_root / 'initdb-password.txt'
    password_file.write_text(password, encoding='utf-8')
    env = {**os.environ, 'PGPASSWORD': password, 'PGCLIENTENCODING': 'UTF8'}
    try:
        native('initdb', ['-D', cluster, '-U', 'backup_test', '--auth-host=scram-sha-256',
                        '--auth-local=trust', '--pwfile=' + str(password_file),
                        '--encoding=UTF8', '--locale=C', '--no-instructions'], run_root / 'initdb.log', env)
    finally:
        password_file.unlink(missing_ok=True)
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    settings = dict(host='127.0.0.1', port=port, user='backup_test', password=password, connect_timeout=1)
    with (run_root / 'postgres.log').open('wb') as server_log:
        server = subprocess.Popen([str(PG_BIN / 'postgres.exe'), '-D', str(cluster),
            '-h', '127.0.0.1', '-p', str(port), '-c', 'log_statement=none',
            '-c', 'log_min_error_statement=panic'], env=env, stdout=server_log,
            stderr=subprocess.STDOUT, creationflags=FLAGS)
        try:
            deadline = time.monotonic() + 30
            while True:
                if server.poll() is not None:
                    raise RuntimeError('Private restore cluster exited before readiness')
                try:
                    with psycopg.connect(dbname='postgres', **settings) as connection:
                        actual = connection.execute("SELECT inet_server_port(), current_setting('data_directory')").fetchone()
                        if actual[0] != port or Path(actual[1]).resolve() != cluster.resolve():
                            raise RuntimeError('Unexpected restore cluster')
                    break
                except psycopg.OperationalError:
                    if time.monotonic() > deadline:
                        raise RuntimeError('Private restore readiness timeout') from None
                    time.sleep(0.2)
            database = 'ocr_backup_restore_' + uuid4().hex
            with psycopg.connect(dbname='postgres', autocommit=True, **settings) as connection:
                connection.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(database)))
            restore_env = {**env, 'PGHOST': '127.0.0.1', 'PGPORT': str(port), 'PGUSER': 'backup_test', 'PGDATABASE': database}
            native('pg_restore', ['--exit-on-error', '--single-transaction', '--no-owner', '--no-privileges',
                                 '--dbname=' + database, backup_root / 'database.dump'], run_root / 'restore.log', restore_env)
            with psycopg.connect(dbname=database, **settings) as connection:
                restored_version = connection.execute('SHOW server_version').fetchone()[0]
                checked = verify_database(connection, manifest, backup_root)
            return {'passed': True, 'server_version': restored_version,
                    'documents_checked': checked, 'port': port}
        finally:
            if server.poll() is None:
                try:
                    native('pg_ctl', ['-D', cluster, '-m', 'fast', '-w', 'stop'], run_root / 'shutdown.log', env)
                finally:
                    if server.poll() is None:
                        server.terminate()  # Only the private server this function started.
            server.wait(timeout=20)


def backup(stage_only=False, result_file=None):
    settings = source_settings()
    storage = ROOT / 'storage'
    run_id = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid4().hex[:8]
    destination = ROOT / '.cache' / ('deployment-backup-' + run_id)
    destination.mkdir(parents=True, exist_ok=False)
    manifest = {'run_id': run_id, 'source_writes': False, 'production_migration': False,
                'backup_complete': False, 'restore_postgresql17': False}
    write_json(destination / 'manifest.json', manifest)
    if result_file:
        result_file = Path(result_file).resolve()
        if not result_file.is_relative_to((ROOT / '.cache').resolve()):
            raise RuntimeError('Backup result file must remain in workspace .cache')
        write_json(result_file, {'backup': str(destination.relative_to(ROOT))})
    try:
        with psycopg.connect(**settings) as connection:
            connection.execute('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY')
            connection.execute("SET LOCAL TIME ZONE 'UTC'")
            version, number, database = connection.execute(
                "SELECT version(), current_setting('server_version_num')::int, current_database()").fetchone()
            if number // 10000 != 17 or database != settings['dbname']:
                raise RuntimeError('Expected PostgreSQL 17 source; refusing an unexpected target')
            manifest['source_version'] = version
            manifest['columns'] = [row[0] for row in connection.execute(
                "SELECT column_name FROM information_schema.columns WHERE table_schema='public' AND table_name='documents' ORDER BY ordinal_position")]
            manifest['document_count'], manifest['documents_sha256'] = fingerprint(connection, manifest['columns'])
            manifest['audit_count'], manifest['audit_sha256'] = audit_fingerprint(connection)
            manifest['grade_audit_count'], manifest['grade_audit_sha256'] = audit_fingerprint(connection, grade=True)
            has_lifecycle = 'revoked_at' in manifest['columns']
            manifest['revoked_count'] = connection.execute('SELECT count(*) FROM documents WHERE revoked_at IS NOT NULL').fetchone()[0] if has_lifecycle else 0
            snapshot = connection.execute('SELECT pg_export_snapshot()').fetchone()[0]
            env = {**os.environ, 'PGHOST': '127.0.0.1', 'PGPORT': str(settings['port']),
                   'PGUSER': settings['user'], 'PGDATABASE': settings['dbname'],
                   'PGPASSWORD': settings['password'], 'PGCLIENTENCODING': 'UTF8'}
            manifest['dump_utility'] = native('pg_dump', ['--version'], destination / 'dump-version.log', env)
            native('pg_dump', ['--format=custom', '--snapshot=' + snapshot,
                              '--lock-wait-timeout=10s', '--file=' + str(destination / 'database.dump')],
                   destination / 'dump.log', env)
            native('pg_restore', ['--list', destination / 'database.dump'], destination / 'archive-toc.private.txt', env)
            files = []
            for source in sorted(storage.rglob('*')):
                if source.is_symlink():
                    raise RuntimeError('Unexpected storage symlink; manual review required')
                if not source.is_file():
                    continue
                relative = source.relative_to(storage)
                target = destination / 'storage' / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
                expected = file_hash(source)
                if file_hash(target) != expected:
                    raise RuntimeError('Storage changed during copy; backup is incomplete')
                files.append({'path': relative.as_posix(), 'sha256': expected, 'bytes': target.stat().st_size})
            # Cross-check every snapshot row against both host originals and
            # the currently served API image, without printing image/personnel data.
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for document_id, path, expected in connection.execute('SELECT id, image_path, sha256 FROM documents'):
                image = (storage / path).resolve()
                copied = (destination / 'storage' / path).resolve()
                if not image.is_relative_to(storage.resolve()) or not copied.is_relative_to((destination / 'storage').resolve()):
                    raise RuntimeError('Unexpected image path')
                if file_hash(image) != expected or file_hash(copied) != expected:
                    raise RuntimeError('Original or backup image does not match database SHA-256')
                with opener.open(f'http://127.0.0.1:8001/api/documents/{document_id}/image', timeout=20) as response:
                    if sha256(response.read()).hexdigest() != expected:
                        raise RuntimeError('Running app image differs from host backup')
            connection.rollback()  # Read-only snapshot; no production writes.
        manifest['database_dump_sha256'] = file_hash(destination / 'database.dump')
        manifest['database_dump_bytes'] = (destination / 'database.dump').stat().st_size
        manifest['storage_file_count'] = len(files)
        manifest['storage_bytes'] = sum(item['bytes'] for item in files)
        manifest['artifacts_complete'] = True
        write_json(destination / 'storage-manifest.private.json', files)
        if stage_only:
            # The operator workflow MUST verify restore/migration on a private
            # PostgreSQL17 container before this backup can authorize deployment.
            manifest['native_restore'] = {'not_run': True}
        else:
            manifest['native_restore'] = verify_restore_native(destination, manifest)
            manifest['backup_complete'] = True
        write_json(destination / 'manifest.json', manifest)
        print('Host backup:', destination.relative_to(ROOT))
        print(json.dumps({key: manifest[key] for key in ('backup_complete', 'document_count', 'database_dump_bytes', 'storage_file_count', 'storage_bytes', 'native_restore', 'restore_postgresql17')}, indent=2))
        return 0
    except Exception as error:
        manifest['error_type'] = type(error).__name__
        if isinstance(error, RuntimeError):
            manifest['error_stage'] = str(error)
        write_json(destination / 'manifest.json', manifest)
        print('Backup incomplete; production unchanged. Private diagnostics:', destination.relative_to(ROOT), type(error).__name__)
        return 2


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage-only', action='store_true', help='Leave backup unverified for the mandatory private PG17 verification step')
    parser.add_argument('--result-file', type=Path)
    args = parser.parse_args()
    raise SystemExit(backup(args.stage_only, args.result_file))
