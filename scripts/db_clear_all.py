import argparse
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import DB_PATH

TABLES = [
    'staging_snapshot', 'snapshot',
    'concurrency_minute', 'write_rate_minute',
    'concurrency_daily', 'write_rate_daily',
    'baseline_7x24', 'baseline_daytype',
    'daily_bucket', 'anomaly_candidate',
    'anomaly_day', 'pending_publish', 'quality_anomaly',
]

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--yes', action='store_true', help='Skip confirmation')
    p.add_argument('--tables', nargs='*', help='Clean specific table，default=all')
    a = p.parse_args()

    targets = a.tables if a.tables else TABLES
    if not a.yes:
        ans = input(f'confirm delete ALL data from {len(targets)} tables? [y/N] ')
        if ans.lower() != 'y':
            print('aborted')
            return

    conn = sqlite3.connect(DB_PATH)
    total = 0
    for t in targets:
        try:
            with conn:
                cur = conn.execute(f'DELETE FROM {t}')
                n = cur.rowcount
            total += n
            print(f'  {t}: deleted {n} rows')
        except sqlite3.OperationalError as e:
            print(f'  {t}: skip ({e})')
    conn.close()
    print(f'total deleted: {total} rows')

if __name__ == '__main__':
    main()
