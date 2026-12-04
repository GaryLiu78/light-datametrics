import sqlite3
from contextlib import contextmanager
from config import DB_PATH


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA synchronous=NORMAL')
    try:
        yield conn
    finally:
        conn.close()


def replace_by_date(conn, table, stat_date, df):
    with conn:
        conn.execute(f'DELETE FROM {table} WHERE stat_date=?', (stat_date,))
        if df is not None and not df.empty:
            df.to_sql(table, conn, if_exists='append', index=False)


def replace_by_metric(conn, table, metric, df):
    with conn:
        conn.execute(f'DELETE FROM {table} WHERE metric=?', (metric,))
        if df is not None and not df.empty:
            df.to_sql(table, conn, if_exists='append', index=False)


def integrity_check():
    conn = sqlite3.connect(DB_PATH)
    r = conn.execute('PRAGMA integrity_check').fetchone()[0]
    conn.close()
    return r
