import argparse
import sqlite3
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from config import DB_PATH

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--table', required=True, help='table name')
    p.add_argument('--date', help='delete data of stat_date')
    p.add_argument('--all', action='store_true', help='delete all tables data')
    p.add_argument('--yes', action='store_true', help='skip confirmation')
    a = p.parse_args()

    conn = sqlite3.connect(DB_PATH)

    if a.date:
        sql = f"DELETE FROM {a.table} WHERE stat_date=?"
        params = (a.date,)
        desc = f'{a.table} WHERE stat_date={a.date}'
    elif a.all:
        sql = f"DELETE FROM {a.table}"
        params = ()
        desc = f'{a.table} ALL'
    else:
        print('need --date or --all')
        return

    if not a.yes:
        ans = input(f'confirm delete {desc}? [y/N] ')
        if ans.lower() != 'y':
            print('aborted')
            return

    with conn:
        cur = conn.execute(sql, params)
        n = cur.rowcount
    conn.close()
    print(f'deleted {n} rows from {desc}')


if __name__ == '__main__':
    main()
