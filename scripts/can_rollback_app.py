"""Read-only gate for returning to an old image that cannot filter revoked rows."""
from pathlib import Path
import argparse
import json
import psycopg
from backup_deployment import source_settings, fingerprint, file_hash, ROOT

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--backup', type=Path, required=True)
args = parser.parse_args()
try:
    manifest = json.loads((args.backup / 'manifest.json').read_text(encoding='utf-8'))
    with psycopg.connect(**source_settings(), options='-c default_transaction_read_only=on') as connection:
        connection.execute("SET TIME ZONE 'UTC'")
        if fingerprint(connection, manifest['columns']) != (manifest['document_count'], manifest['documents_sha256']):
            raise RuntimeError('Original data changed')
        if connection.execute("SELECT to_regclass('public.document_lifecycle_events')").fetchone()[0]:
            if connection.execute('SELECT count(*) FROM document_lifecycle_events').fetchone()[0] != 0:
                raise RuntimeError('Lifecycle history exists')
        if connection.execute("SELECT count(*) FROM information_schema.columns WHERE table_schema='public' AND table_name='documents' AND column_name='revoked_at'").fetchone()[0]:
            if connection.execute('SELECT count(*) FROM documents WHERE revoked_at IS NOT NULL').fetchone()[0] != 0:
                raise RuntimeError('Revoked records exist')
    inventory = json.loads((args.backup / 'storage-manifest.private.json').read_text(encoding='utf-8'))
    if not all(file_hash(ROOT / 'storage' / item['path']) == item['sha256'] for item in inventory):
        raise RuntimeError('Original image changed')
except Exception:
    print('Old-image rollback denied: data/lifecycle/backup requires manual review.')
    raise SystemExit(2)
print('Old-image rollback allowed: original snapshot unchanged and no lifecycle events.')
