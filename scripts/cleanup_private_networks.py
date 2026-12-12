"""Remove ONLY leftover private Docker networks created by OCR verification probes.

Default is a dry run that lists candidates. ``--apply`` removes a network only
when its name matches an exact probe pattern AND no container is attached.
Never touches production (``ocr_quyet_dinh_default``), other projects,
containers, images or volumes. Leftover probe networks exhaust Docker's
address pools ("all predefined address pools have been fully subnetted").
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys

PROBE_NETWORK = re.compile(r'(?:ocr_rollback_network_|ocr-grade-browser-|ocr_port_probe_)[0-9a-f]{32}')


def is_private_probe_network(name: str) -> bool:
    return bool(PROBE_NETWORK.fullmatch(name or ''))


def remove_private_network(cli, network: str) -> bool:
    """Detach and remove one probe network created by a run; never raises.

    ``cli(arguments)`` runs ``docker *arguments`` and raises RuntimeError on a
    non-zero exit. Probe containers are already stopped and are kept for audit.
    """
    if not is_private_probe_network(network):
        return False
    try:
        attached = json.loads(cli(['network', 'inspect', '--format', '{{json .Containers}}', network]) or '{}') or {}
        for container in attached:
            cli(['network', 'disconnect', '--force', network, container])
        cli(['network', 'rm', network])
        return True
    except (RuntimeError, ValueError):
        return False


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Remove unused probe networks (default: list only)')
    args = parser.parse_args(argv)
    docker = shutil.which('docker')
    if not docker:
        print(json.dumps({'passed': False, 'error': 'docker unavailable'}))
        return 2

    def cli(arguments):
        result = subprocess.run([docker, *arguments], capture_output=True, timeout=30)
        if result.returncode:
            raise RuntimeError('Docker command failed')
        return result.stdout.decode('utf-8').strip()

    names = [n for n in cli(['network', 'ls', '--format', '{{.Name}}']).splitlines() if is_private_probe_network(n)]
    report = {'passed': True, 'apply': args.apply, 'candidates': len(names), 'removed': [], 'in_use': [], 'failed': []}
    for name in names:
        attached = json.loads(cli(['network', 'inspect', '--format', '{{json .Containers}}', name]) or '{}') or {}
        if attached:
            report['in_use'].append(name)  # A running probe still owns it.
        elif args.apply:
            try:
                cli(['network', 'rm', name])
                report['removed'].append(name)
            except RuntimeError:
                report['failed'].append(name)
    report['passed'] = not report['failed']
    print(json.dumps(report, indent=2))
    return 0 if report['passed'] else 2


if __name__ == '__main__':
    sys.exit(main())
