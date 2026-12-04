import argparse
import sqlite3
from datetime import datetime, timezone
from config import DB_PATH
from tasks import l1c_publish

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--date', required=True)
    p.add_argument('--by', required=True)
    p.add_argument('--note', default='')
    a = p.parse_args()

    conn = sqlite3.connect(DB_PATH)
    row = conn.execute(
        "SELECT audit_status, block_reason, published_at FROM pending_publish WHERE stat_date=?",
        (a.date,)).fetchone()
    if not row:
        print(f'no audit record for {a.date}')
        raise SystemExit(1)
    status, reason, published_at = row
    if published_at:
        print(f'{a.date} already published at {published_at}')
        raise SystemExit(0)
    if status != 'blocked':
        print(f'{a.date} status={status}, no override needed; publishing directly')
        conn.close()
        l1c_publish.run(a.date)
        return

    print(f'block reason: {reason}')
    with conn:
        conn.execute(
            "UPDATE pending_publish SET audit_status='overridden', "
            "overridden_by=?, overridden_at=?, override_note=? WHERE stat_date=?",
            (a.by, datetime.now(timezone.utc).isoformat(), a.note, a.date))
    conn.close()

    l1c_publish.run(a.date, allow_blocked=True)
    print(f'overridden and published {a.date}')

if __name__ == '__main__':
    main()
