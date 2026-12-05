import json
import logging
import pandas as pd
from config import (CONF, RAW, STAGING_DIR, STATUS_COMPLETE, STATUS_PARTIAL,
                    DURATION_MISMATCH_ABS, DURATION_MISMATCH_REL)
from db import get_conn

log = logging.getLogger('l1_staging')
SNAPSHOT_COLS = ['stat_date', 'rid', 'as_time', 'ae_time',
                 'status', 'duration', 'volume', 'cid', 'pid', 'trigger',
                 'source_table', 'is_valid', 'is_cross_day',
                 'et_missing', 'duration_mismatch']

def _load_conf():
    return json.loads(CONF.read_text(encoding='utf-8'))

def _read_all(stat_date, columns):
    conf = _load_conf()
    dfs = []
    for db in conf['databases']:
        for prefix, src in [('rec', 'record'), ('del', 'delete')]:
            f = RAW / stat_date / f'{prefix}_{db["lib"]}.dat'
            if not f.exists():
                raise RuntimeError(f'missing {f}, export may have failed or not run')
            content = f.read_text(encoding='utf-8', errors='ignore').strip()
            if not content:
                log.warning(f'empty file {f}, skip')
                continue
            if 'SP2-' in content or 'ERR-' in content:
                raise RuntimeError(f'sqlplus error in {f}: {content[:500]}')
            df = pd.read_csv(f, sep='|', header=None, names=columns,
                             dtype={c: str for c in columns if 'time' in c},
                             keep_default_na=True, engine='python')
            if df.shape[1] != len(columns):
                raise RuntimeError(
                    f'{f} has {df.shape[1]} columns, expected {len(columns)}; '
                    f'first line: {content.splitlines()[0][:200]}')
            df['source_table'] = src
            dfs.append(df)
    if not dfs:
        raise RuntimeError(f'no valid data files for {stat_date}')
    return pd.concat(dfs, ignore_index=True)

def _split_cross_day(df):
    same_day = df[df['is_cross_day'] == 0].copy()
    cross = df[df['is_cross_day'] == 1].copy()
    if cross.empty:
        return same_day
    rows = []
    for _, r in cross.iterrows():
        s, e = r['as_time'], r['ae_time']
        total_sec = (e - s).total_seconds()
        if total_sec <= 0:
            rows.append(r.to_dict())
            continue
        day_end = pd.Timestamp(s.date()) + pd.Timedelta(days=1)
        r1 = (day_end - s).total_seconds() / total_sec
        r2 = (e - day_end).total_seconds() / total_sec

        d1 = r.to_dict()
        d1['actual_end_time'] = day_end
        d1['duration'] = int(round(r['duration'] * r1))
        d1['size'] = int(round(r['size'] * r1))
        d1['is_cross_day'] = 1
        rows.append(d1)

        d2 = r.to_dict()
        d2['actual_start_time'] = day_end
        d2['duration'] = int(round(r['duration'] * r2))
        d2['size'] = int(round(r['size'] * r2))
        d2['is_cross_day'] = 1
        rows.append(d2)
    return pd.concat([same_day, pd.DataFrame(rows)], ignore_index=True)

def _derive_fields(df):
    df = df.copy()
    for c in ['as_time', 'ae_time']:
        df[c] = pd.to_datetime(df[c], format='%Y%m%d%H%M%S', errors='coerce')
    df['status'] = pd.to_numeric(df['status'], errors='coerce').fillna(-999).astype(int)
    df['duration'] = pd.to_numeric(df['duration'], errors='coerce').fillna(0).astype(int)
    df['size'] = pd.to_numeric(df['volume'], errors='coerce').fillna(0).astype(int)
    for c in ['cid', 'pid', 'trigger', 'rid']:
        df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0).astype('int64')

    df['is_valid_recording'] = df['status'].isin([STATUS_COMPLETE, STATUS_PARTIAL])
    df['et_missing'] = (df['is_valid'] & df['ae_time'].isna()).astype(int)
    df['is_cross_day'] = ((df['as_time'].dt.date != df['ae_time'].dt.date)
                          & df['ae_time'].notna()).astype(int)
    delta = (df['ae_time'] - df['as_time']).dt.total_seconds()
    df['duration_mismatch'] = ((df['duration'] - delta).abs()
                               > (DURATION_MISMATCH_ABS + DURATION_MISMATCH_REL * df['duration'])).astype(int)
    return df

def run(stat_date):
    conf = _load_conf()
    df = _read_all(stat_date, conf['columns'])
    df = _derive_fields(df)
    df = _split_cross_day(df)

    df['stat_date'] = df['as_time'].dt.strftime('%Y-%m-%d')
    df = df[df['stat_date'] == stat_date].copy()
    if df.empty:
        raise RuntimeError(f'no rows belong to {stat_date} after cross-day split')

    for c in ['as_time', 'ae_time']:
        df[c] = df[c].dt.strftime('%Y-%m-%dT%H:%M:%S')
    for c in ['is_valid', 'is_cross_day', 'et_missing', 'duration_mismatch']:
        df[c] = df[c].astype(int)

    out = df[SNAPSHOT_COLS].copy()

    with get_conn() as conn:
        with conn:
            conn.execute("DELETE FROM staging_snapshot WHERE stat_date=?", (stat_date,))
            out.to_sql('staging_snapshot', conn, if_exists='append', index=False)

    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    out.to_csv(STAGING_DIR / f'{stat_date}.csv', index=False)
    log.info(f'staging written for {stat_date}: {len(out)} rows, '
             f'cross_day={int(out["is_cross_day"].sum())}, '
             f'invalid={int((out["is_valid_recording"] == 0).sum())}')
