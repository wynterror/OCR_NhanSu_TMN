"""Check the actual local CLI with private state, without auth/model calls."""
from pathlib import Path
import json
import os
import queue
import shutil
import subprocess
import threading
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def codex_command(tmp_path):
    shell = shutil.which('powershell.exe')
    if os.name != 'nt' or not shell or not shutil.which('codex.cmd'):
        pytest.skip('Local Windows Codex CLI is not installed')
    state = tmp_path / 'codex-state'
    state.mkdir()
    return [shell, '-NoProfile', '-File', str(ROOT / 'scripts' / 'codex-project.ps1'),
            '-StateDirectory', str(state)]


def test_codex_explicit_state_avoids_home_directory_error(codex_command):
    result = subprocess.run(codex_command + ['--version'], capture_output=True,
                            text=True, encoding='utf-8', timeout=20)
    assert result.returncode == 0
    assert 'codex-cli ' in result.stdout
    assert 'Could not find home directory' not in result.stderr
    assert 'Access is denied' not in result.stderr


def test_codex_app_server_discovers_project_skills(codex_command):
    process = subprocess.Popen(codex_command + ['app-server', '--stdio'], cwd=ROOT,
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True, encoding='utf-8')
    lines = queue.Queue()
    thread = threading.Thread(target=lambda: [lines.put(line) for line in process.stdout], daemon=True)
    thread.start()

    def send(message):
        process.stdin.write(json.dumps(message) + '\n')
        process.stdin.flush()

    def receive(identifier):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            try:
                line = lines.get(timeout=0.2)
            except queue.Empty:
                if process.poll() is not None:
                    pytest.fail('Codex app-server exited before responding')
                continue
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue
            if message.get('id') == identifier:
                assert 'error' not in message, 'Codex rejected the protocol request'
                return message['result']
        pytest.fail('Codex app-server response timeout')

    try:
        send({'id': 1, 'method': 'initialize', 'params': {'clientInfo': {'name': 'ocr-tests', 'version': '1.0.0'}}})
        receive(1)
        send({'method': 'initialized'})
        send({'id': 2, 'method': 'skills/list', 'params': {'cwds': [str(ROOT)], 'forceReload': True}})
        result = receive(2)
        assert not [error for entry in result['data'] for error in entry['errors']]
        expected = {'modern-web-guidance', 'vietnamese-ocr-engineer', 'decision-kie-engineer',
                    'postgresql-data-engineer', 'ocr-qa-engineer'}
        installed = {skill['name'] for entry in result['data'] for skill in entry['skills']}
        assert expected <= installed
    finally:
        process.stdin.close()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
