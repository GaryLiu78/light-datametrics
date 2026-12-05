import logging
import pandas as pd
from db import get_conn, replace_by_date

log = logging.getLogger('l2a_concurrency')

def _scan_events(sub, stat_date, tt):
    starts = pd.DataFrame({'time': sub['as_time'], 'delta': 1})
    ends = pd.DataFrame({'time': sub['ae_time'], 'delta': -1})
    events = pd.concat([starts, ends]).sort_values(['time', 'delta'])
    events['current'] = events['delta'].cumsum()
    events['minute'] = events['time'].dt.floor('min')

    minute_max = events.groupby('minute')['current'].max()
    idx = pd.date_range(minute_max.index.min(), minute_max.index.max(), freq='min')
    minute_max = minute_max.reindex(idx).ffill().fillna(0)

    return pd.DataFrame({
        'stat_date': stat_date,
        'minute': minute_max.index.strftime('%Y-%m-%dT%H:%M:00'),
        'trigger_type': str(tt),
        'concurrency': minute_max.values.astype(int),
    })

def run(stat_date):
    with get_conn() as conn:
        df = pd.read_sql_query(
            "SELECT * FROM snapshot WHERE stat_date=? AND is_valid=1 AND end_time_missing=0",
            conn, params=(stat_date,))
    if df.empty:
        log.warning(f'no valid snapshot for {stat_date}')
        return

    df['as_time'] = pd.to_datetime(df['as_time'])
    df['ae_time'] = pd.to_datetime(df['ae_time'])

    frames = []
    frames.append(_scan_events(df, stat_date, 'all'))
    for tt in [0, 1]:
        sub = df[df['trigger'] == tt]
        if sub.empty:
            continue
        frames.append(_scan_events(sub, stat_date, tt))

    out = pd.concat(frames, ignore_index=True)
    with get_conn() as conn:
        replace_by_date(conn, 'concurrency_minute', stat_date, out)
    log.info(f'concurrency_minute {stat_date}: {len(out)} rows, '
             f'peak_all={out[out["trigger_type"]=="all"]["concurrency"].max()}')
