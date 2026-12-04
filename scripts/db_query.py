import argparse
import sqlite3
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import DB_PATH

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--sql', help='run SQL')
    p.add_argument('--tables', action='store_true', help='list tables')
    p.add_argument('--schema', help='desc table')
    p.add_argument('--dates', action='store_true', help='query stat_date distribution per of table')
    p.add_argument('--count', help='count table rows')
    a = p.parse_args()

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    if a.tables:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
        print('tables:')
        for r in rows:
            print(f'  {r["name"]}')
    elif a.schema:
        rows = conn.execute(f"PRAGMA table_info({a.schema})").fetchall()
        print(f'schema of {a.schema}:')
        for r in rows:
            print(f'  {r["cid"]:2d} {r["name"]:25s} {r["type"]:10s} '
                  f'notnull={r["notnull"]} pk={r["pk"]}')
    elif a.dates:
        tables = [r['name'] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT IN ('anomaly_day','pending_publish','quality_anomaly','baseline_7x24','baseline_daytype') "
            "ORDER BY name").fetchall()]
        for t in tables:
            try:
                rows = conn.execute(
                    f"SELECT stat_date, COUNT(*) AS c FROM {t} GROUP BY stat_date ORDER BY stat_date").fetchall()
                print(f'\n{t}:')
                for r in rows:
                    print(f'  {r["stat_date"]}  {r["c"]}')
            except sqlite3.OperationalError as e:
                print(f'\n{t}: skip ({e})')
    elif a.count:
        n = conn.execute(f"SELECT COUNT(*) FROM {a.count}").fetchone()[0]
        print(f'{a.count}: {n} rows')
    elif a.sql:
        rows = conn.execute(a.sql).fetchall()
        if rows:
            cols = rows[0].keys()
            print(' | '.join(cols))
            for r in rows:
                print(' | '.join(str(r[c]) for c in cols))
        else:
            print('(no rows)')

    conn.close()

if __name__ == '__main__':
    main()
