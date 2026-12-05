import logging
import pandas as pd
from db import get_conn
from report.html_report import build

log = logging.getLogger('l5_report')

def run(stat_date):
    with get_conn() as conn:
        daily = pd.read_sql_query(
            "SELECT * FROM concurrency_daily WHERE stat_date=?",
            conn, params=(stat_date,)).to_dict('records')
        minute = pd.read_sql_query(
            "SELECT minute, concurrency FROM concurrency_minute "
            "WHERE stat_date=? AND trigger='all' ORDER BY minute",
            conn, params=(stat_date,)).to_dict('records')
        bucket = pd.read_sql_query(
            "SELECT weekday, hour, value FROM daily_bucket "
            "WHERE stat_date=? AND metric='concurrency'",
            conn, params=(stat_date,)).to_dict('records')
        baseline = pd.read_sql_query(
            "SELECT * FROM baseline_7x24 WHERE metric='concurrency'",
            conn).to_dict('records')
        cand = pd.read_sql_query(
            "SELECT * FROM anomaly_candidate WHERE stat_date=?",
            conn, params=(stat_date,)).to_dict('records')

    p = build(stat_date, daily, minute, bucket, baseline, cand)
    log.info(f'report written: {p} (minute={len(minute)}, bucket={len(bucket)}, '
             f'baseline={len(baseline)}, candidate={len(cand)})')
