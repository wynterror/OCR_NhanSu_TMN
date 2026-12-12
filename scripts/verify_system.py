"""Run pytest against a fresh, private PostgreSQL cluster and synthetic images.

Real-image verification is opt-in with --real-image and --ground-truth.

Requires requirements-dev.txt in the invoking interpreter. Never uses .env or
DATABASE_URL, never connects to the installed service, and never drops a DB.
Cluster files and test artifacts are retained under the Git-ignored .cache.
"""
from __future__ import annotations

from pathlib import Path
from uuid import uuid4
import importlib.util
import argparse
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--real-image', type=Path, help='Opt in to a real image; results remain private in .cache')
    parser.add_argument('--ground-truth', type=Path, help='Reviewed six-field JSON for the real image')
    args = parser.parse_args()
    if bool(args.real_image) != bool(args.ground_truth):
        parser.error('--real-image and --ground-truth must be supplied together')
    if args.real_image and (not args.real_image.is_file() or not args.ground_truth.is_file()):
        parser.error('Real image and ground truth must exist')
    required = ('pytest', 'fastapi', 'sqlalchemy', 'psycopg', 'PIL', 'pytesseract', 'httpx', 'dotenv', 'openpyxl')
    missing = [name for name in required if importlib.util.find_spec(name) is None]
    if missing:
        print('BLOCKED: missing Python packages: ' + ', '.join(missing))
        print('Install requirements-dev.txt into this interpreter before running verification.')
        return 2
    import psycopg
    from psycopg import sql
    from sqlalchemy import URL

    pg_bin = Path(os.environ.get('OCR_POSTGRES_BIN', r'C:\Program Files\PostgreSQL\18\bin'))
    executables = {name: pg_bin / (name + ('.exe' if os.name == 'nt' else '')) for name in ('initdb', 'postgres', 'pg_ctl')}
    if not all(file.is_file() for file in executables.values()):
        print('BLOCKED: set OCR_POSTGRES_BIN to the installed PostgreSQL bin directory.')
        return 2
    tesseract = os.environ.get('TESSERACT_CMD') or shutil.which('tesseract')
    if not tesseract and os.name == 'nt':
        candidate = Path(r'C:\Program Files\Tesseract-OCR\tesseract.exe')
        if candidate.is_file():
            tesseract = str(candidate)
    if not tesseract:
        print('BLOCKED: Tesseract executable is missing.')
        return 2

    marker = uuid4().hex
    run_root = ROOT / '.cache' / ('system-verification-' + marker)
    run_root.mkdir(parents=True, exist_ok=False)
    cluster = run_root / 'pgdata'
    password = secrets.token_urlsafe(24)
    password_file = run_root / 'initdb-password.txt'
    password_file.write_text(password, encoding='utf-8')
    creationflags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    child_env = {**os.environ, 'PYTHONUTF8': '1', 'TESSERACT_CMD': tesseract}
    child_env['PATH'] = str(pg_bin) + os.pathsep + child_env.get('PATH', '')
    try:
        init = subprocess.run([
            str(executables['initdb']), '-D', str(cluster), '-U', 'ocr_test',
            '--auth-host=scram-sha-256', '--auth-local=trust',
            '--pwfile=' + str(password_file), '--encoding=UTF8', '--locale=C', '--no-instructions',
        ], env=child_env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=creationflags)
    finally:
        password_file.unlink(missing_ok=True)
    (run_root / 'initdb.log').write_bytes(init.stdout)
    if init.returncode:
        print('BLOCKED: initdb failed; private diagnostics: ' + str(run_root.relative_to(ROOT)))
        return 2
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    database = 'ocr_test_' + marker
    connection_options = {'host': '127.0.0.1', 'port': port, 'user': 'ocr_test', 'password': password, 'connect_timeout': 1}
    report = {'run_id': marker, 'production_access': False, 'database_deleted': False, 'port': port}
    exit_code = 2
    with (run_root / 'postgres.log').open('wb') as server_log:
        # Direct launch avoids pg_ctl's restricted-token re-exec failure inside
        # the Windows sandbox. It runs under the same token, with no elevation.
        server = subprocess.Popen([
            str(executables['postgres']), '-D', str(cluster), '-h', '127.0.0.1', '-p', str(port),
            '-c', 'log_statement=none', '-c', 'log_min_error_statement=panic',
        ], env=child_env, stdout=server_log, stderr=subprocess.STDOUT, creationflags=creationflags)
        try:
            deadline = time.monotonic() + 25
            while True:
                if server.poll() is not None:
                    raise RuntimeError('Private PostgreSQL server exited before readiness')
                try:
                    with psycopg.connect(dbname='postgres', **connection_options) as connection:
                        actual_port, actual_directory = connection.execute(
                            "SELECT inet_server_port(), current_setting('data_directory')"
                        ).fetchone()
                        if actual_port != port or Path(actual_directory).resolve() != cluster.resolve():
                            raise RuntimeError('Refusing to use an unexpected PostgreSQL cluster')
                    break
                except psycopg.OperationalError:
                    if time.monotonic() >= deadline:
                        raise RuntimeError('Private PostgreSQL readiness timeout') from None
                    time.sleep(0.2)
            with psycopg.connect(dbname='postgres', autocommit=True, **connection_options) as connection:
                connection.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(database)))
            url = URL.create('postgresql+psycopg', username='ocr_test', password=password,
                             host='127.0.0.1', port=port, database=database)
            child_env['OCR_TEST_DATABASE_URL'] = url.render_as_string(hide_password=False)
            child_env['OCR_TEST_RUN_ID'] = marker
            child_env['OCR_TEST_SERVER_PORT'] = str(port)
            # Never pass an inherited production URL to the test process.
            child_env['DATABASE_URL'] = child_env['OCR_TEST_DATABASE_URL']
            child_env['STORAGE_DIR'] = str(run_root / 'images')
            result = subprocess.run([
                sys.executable, '-m', 'pytest', '-q', '--tb=short',
                '--basetemp=' + str(run_root / 'pytest-tmp'),
                '--junitxml=' + str(run_root / 'pytest.xml'),
            ], cwd=ROOT, env=child_env, creationflags=creationflags)
            exit_code = result.returncode
            report['pytest_exit_code'] = exit_code
            xml_path = run_root / 'pytest.xml'
            if xml_path.is_file():
                suites = ET.parse(xml_path).getroot().findall('testsuite')
                for key in ('tests', 'failures', 'errors', 'skipped'):
                    report[key] = sum(int(suite.get(key, '0')) for suite in suites)
            if args.real_image:
                real_result = subprocess.run([
                    sys.executable, str(ROOT / 'scripts' / 'verify_real_image.py'),
                    '--image', str(args.real_image.resolve()), '--ground-truth', str(args.ground_truth.resolve()),
                    '--output', str(run_root / 'real-image'),
                ], cwd=ROOT, env=child_env, creationflags=creationflags)
                report['real_image_exit_code'] = real_result.returncode
                report['real_image_artifacts'] = str((run_root / 'real-image').relative_to(ROOT))
                if real_result.returncode:
                    exit_code = real_result.returncode
        except Exception as error:
            # Avoid printing connection strings, authentication secrets or raw OCR.
            report['runner_error'] = type(error).__name__
            exit_code = 2
            print('Verification runner failed: ' + type(error).__name__ + '; inspect private diagnostics.')
        finally:
            if server.poll() is None:
                stopped = subprocess.run([
                    str(executables['pg_ctl']), '-D', str(cluster), '-m', 'fast', '-w', 'stop',
                ], env=child_env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    creationflags=creationflags, timeout=30)
                (run_root / 'shutdown.log').write_bytes(stopped.stdout)
                if stopped.returncode and server.poll() is None:
                    server.terminate()  # Only the process this runner started.
            server.wait(timeout=15)
            report['private_server_stopped'] = server.poll() is not None
    (run_root / 'summary.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('Private verification artifacts: ' + str(run_root.relative_to(ROOT)))
    print(json.dumps(report, indent=2))
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
