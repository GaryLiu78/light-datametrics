import logging
import pandas as pd
from db import get_conn, replace_by_date

log = logging.getLogger('l3a_daily')

def run(stat_date):
    with get_conn() as conn:
        df = pd.read_sql_query(
            "SELECT * FROM concurrency_minute WHERE stat_date=?", conn, params=(stat_date,))
        snap = pd.read_sql_query(
            "SELECT status, trigger FROM snapshot WHERE stat_date=? AND is_valid=1",
            conn, params=(stat_date,))
    if df.empty:
        log.warning(f'no concurrency_minute for {stat_date}')
        return

    rows = []
    for tt, g in df.groupby('trigger'):
        peak = int(g['concurrency'].max())
        peak_time = g.loc[g['concurrency'].idxmax(), 'minute']
        avg = float(g['concurrency'].mean())
        sub = snap if tt == 'all' else snap[snap['trigger'] == int(tt)]
        valid_count = len(sub)
        partial_count = int((sub['status'] == 8).sum())
        partial_rate = partial_count / valid_count if valid_count else 0.0
        rows.append({
            'stat_date': stat_date, 'trigger_type': tt,
            'peak': peak, 'peak_time': peak_time, 'avg': avg,
            'peak_avg_ratio': (peak / avg) if avg else None,
            'valid_count': valid_count, 'partial_count': partial_count,
            'partial_rate': partial_rate,
        })
    out = pd.DataFrame(rows)
    with get_conn() as conn:
        replace_by_date(conn, 'concurrency_daily', stat_date, out)
    log.info(f'concurrency_daily {stat_date}: {len(out)} rows')
