import argparse
import sqlite3
from datetime import datetime, timezone

from config import DB_PATH


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--date', required=True, help='YYYY-MM-DD')
    p.add_argument('--by', required=True)
    p.add_argument('--note', default='')
    a = p.parse_args()

    conn = sqlite3.connect(DB_PATH)
    with conn:
        conn.execute(
            "INSERT OR REPLACE INTO anomaly_day (date, confirmed_by, confirmed_at, note) "
            "VALUES (?,?,?,?)",
            (a.date, a.by, datetime.now(timezone.utc).isoformat(), a.note))
    conn.close()
    print(f'anomaly_day {a.date} confirmed by {a.by}')


if __name__ == '__main__':
    main()
