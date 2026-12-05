import json
import logging
from datetime import datetime, timezone, timedelta
import pandas as pd
from config import BASELINE_WINDOW_WEEKS, SAMPLE_COUNT_MIN
from db import get_conn, replace_by_metric

log = logging.getLogger('l3b_tidal')

def _run_daily_generic(stat_date, source_table, metric, value_col):
    with get_conn() as conn:
        df = pd.read_sql_query(
            f"SELECT * FROM {source_table} WHERE stat_date=? AND trigger='all'",
            conn, params=(stat_date,))
    if df.empty:
        log.warning(f'no {source_table} for {stat_date}')
        return
    df['minute'] = pd.to_datetime(df['minute'])
    df['weekday'] = df['minute'].dt.weekday
    df['hour'] = df['minute'].dt.hour
    bucket = df.groupby(['weekday', 'hour'])[value_col].max().reset_index()
    bucket['stat_date'] = stat_date
    bucket['metric'] = metric
    bucket.rename(columns={value_col: 'value'}, inplace=True)
    with get_conn() as conn:
        with conn:
            conn.execute("DELETE FROM daily_bucket WHERE stat_date=? AND metric=?",
                         (stat_date, metric))
            bucket.to_sql('daily_bucket', conn, if_exists='append', index=False)
    log.info(f'daily_bucket {stat_date} {metric}: {len(bucket)} buckets')

def _run_baseline_generic(metric, source_table, value_col):
    with get_conn() as conn:
        dates = [r[0] for r in conn.execute(
            "SELECT DISTINCT stat_date FROM " + source_table + " "
            "ORDER BY stat_date DESC LIMIT ?",
            (BASELINE_WINDOW_WEEKS * 7,)).fetchall()]
        if not dates:
            log.warning(f'no history for {source_table}')
            return
        ph = ','.join('?' * len(dates))
        df = pd.read_sql_query(
            f"SELECT * FROM {source_table} WHERE trigger='all' AND stat_date IN ({ph})",
            conn, params=dates)
        anomaly = set(pd.read_sql_query("SELECT date FROM anomaly_day", conn)['date'])

    df = df[~df['stat_date'].isin(anomaly)]
    if df.empty:
        log.warning(f'all history dates are anomaly days for {metric}')
        return

    df['minute'] = pd.to_datetime(df['minute'])
    df['weekday'] = df['minute'].dt.weekday
    df['hour'] = df['minute'].dt.hour

    rows = []
    for (wd, h), g in df.groupby(['weekday', 'hour']):
        n = len(g)
        conf = 'normal'
        p95 = g[value_col].quantile(0.95)
        if n < SAMPLE_COUNT_MIN:
            p95 = g[value_col].quantile(0.90)
            conf = 'p90_fallback'
        rows.append({
            'metric': metric, 'weekday': int(wd), 'hour': int(h),
            'avg': float(g[value_col].mean()),
            'p95': float(p95),
            'max': float(g[value_col].max()),
            'sample_count': int(n),
            'anomaly_ratio': 0.0,
            'confidence': conf,
            'updated_at': datetime.now(timezone.utc).isoformat(),
        })
    out = pd.DataFrame(rows)
    with get_conn() as conn:
        replace_by_metric(conn, 'baseline_7x24', metric, out)
    log.info(f'baseline_7x24 {metric}: {len(out)} buckets, '
             f'excluded {len(anomaly)} anomaly days, '
             f'p90_fallback={sum(1 for r in rows if r["confidence"]=="p90_fallback")}')

def run_daily(stat_date):
    _run_daily_generic(stat_date, 'concurrency_minute', 'concurrency', 'concurrency')

def run_baseline():
    _run_baseline_generic('concurrency', 'concurrency_minute', 'concurrency')
