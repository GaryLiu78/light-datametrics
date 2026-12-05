import logging
import pandas as pd
from config import HIGH_RATIO, LOW_RATIO, ANOMALY_DAY_RATIO, ANOMALY_CANDIDATE
from db import get_conn, replace_by_date

log = logging.getLogger('l4_anomaly')

def run(stat_date):
    with get_conn() as conn:
        today = pd.read_sql_query(
            "SELECT * FROM daily_bucket WHERE stat_date=? AND metric='concurrency'",
            conn, params=(stat_date,))
        base = pd.read_sql_query(
            "SELECT weekday, hour, p95 FROM baseline_7x24 WHERE metric='concurrency'", conn)
    if today.empty or base.empty:
        log.warning(f'no daily_bucket or baseline for {stat_date}')
        return

    m = today.merge(base, on=['weekday', 'hour'], how='left')
    m['ratio'] = m['value'] / m['p95'].replace(0, pd.NA)
    m['flag'] = m['ratio'].apply(
        lambda r: 'high' if pd.notna(r) and r > HIGH_RATIO
        else ('low' if pd.notna(r) and r < LOW_RATIO else 'normal'))
    m['is_candidate_day'] = int((m['flag'] != 'normal').mean() > ANOMALY_DAY_RATIO)
    m['stat_date'] = stat_date
    m['metric'] = 'concurrency'
    m.rename(columns={'value': 'actual_value', 'p95': 'baseline_p95'}, inplace=True)
    m = m[['stat_date', 'metric', 'weekday', 'hour', 'actual_value',
           'baseline_p95', 'ratio', 'flag', 'is_candidate_day']]

    with get_conn() as conn:
        replace_by_date(conn, 'anomaly_candidate', stat_date, m)

    ANOMALY_CANDIDATE.mkdir(parents=True, exist_ok=True)
    m.to_csv(ANOMALY_CANDIDATE / f'anomaly_candidate_{stat_date}.csv', index=False)

    is_cand = int(m['is_candidate_day'].iloc[0]) if len(m) else 0
    n_anom = int((m['flag'] != 'normal').sum())
    log.info(f'anomaly_candidate {stat_date}: buckets={len(m)}, '
             f'anomaly_buckets={n_anom}, candidate_day={is_cand}')
    if is_cand:
        log.warning(f'CANDIDATE ANOMALY DAY {stat_date}: {n_anom}/{len(m)} buckets abnormal')
