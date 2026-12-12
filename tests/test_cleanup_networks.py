import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from cleanup_private_networks import is_private_probe_network, remove_private_network  # noqa: E402

HEX = '0123456789abcdef' * 2


def test_only_exact_probe_network_names_match():
    for name in ('ocr_rollback_network_' + HEX, 'ocr-grade-browser-' + HEX, 'ocr_port_probe_' + HEX):
        assert is_private_probe_network(name)
    for name in ('ocr_quyet_dinh_default', 'bridge', 'database_default', 'ocr_rollback_network_' + HEX + 'x',
                 'ocr_rollback_network_' + HEX.upper(), 'x-ocr-grade-browser-' + HEX, '', None):
        assert not is_private_probe_network(name)


def test_remove_detaches_then_removes_and_never_raises():
    calls = []

    def cli(arguments):
        calls.append(arguments)
        return '{"abc": {}}' if arguments[:2] == ['network', 'inspect'] else ''

    network = 'ocr-grade-browser-' + HEX
    assert remove_private_network(cli, network) is True
    assert calls[1] == ['network', 'disconnect', '--force', network, 'abc'] and calls[-1] == ['network', 'rm', network]

    def failing(arguments):
        raise RuntimeError('docker failed')

    assert remove_private_network(failing, network) is False
    calls.clear()
    assert remove_private_network(cli, 'ocr_quyet_dinh_default') is False and calls == []
