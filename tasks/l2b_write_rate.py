import logging
import pandas as pd
from db import get_conn, replace_by_date

log = logging.getLogger('l2b_write_rate')

def run(stat_date):
    with get_conn() as conn:
        df = pd.read_sql_query(
            "SELECT * FROM snapshot WHERE stat_date=? AND is_valid=1 "
            "AND et_missing=0 AND duration>0",
            conn, params=(stat_date,))
    if df.empty:
        log.warning(f'no valid snapshot for {stat_date}')
        return

    df['as_time'] = pd.to_datetime(df['as_time'])
    df['ae_time'] = pd.to_datetime(df['ae_time'])
    df['rate'] = df['volume'] / df['duration'] 

    idx = pd.date_range(
        df['as_time'].min().floor('min'),
        df['ae_time'].max().ceil('min'),
        freq='min')

    rows = []
    for m in idx:
        active = df[(df['as_time'] <= m) & (df['ae_time'] > m)]
        rows.append({
            'stat_date': stat_date,
            'minute': m.strftime('%Y-%m-%dT%H:%M:00'),
            'trigger': 'all',
            'write_rate_mbps': float(active['rate'].sum()),
        })
    out = pd.DataFrame(rows)
    with get_conn() as conn:
        replace_by_date(conn, 'write_rate_minute', stat_date, out)
    log.info(f'write_rate_minute {stat_date}: {len(out)} rows, '
             f'peak_mbps={out["write_rate_mbps"].max():.2f}')
