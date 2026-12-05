import json
import logging
import statistics
from datetime import datetime, timezone, timedelta
import pandas as pd
from config import CONF_DIR
from db import get_conn
from tasks.quality import load_rules, run_record_rules, run_batch_rules

log = logging.getLogger('l1b_audit')

def _compute_metric_on(conn, stat_date, metric, table):
    t = metric['type']
    if t == 'count':
        return conn.execute(f"SELECT COUNT(*) FROM {table} WHERE stat_date=?",
                            (stat_date,)).fetchone()[0]
    if t == 'null_rate':
        col = metric['column']
        total = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE stat_date=?",
                             (stat_date,)).fetchone()[0]
        if total == 0:
            return 0.0
        nulls = conn.execute(
            f"SELECT COUNT(*) FROM {table} WHERE stat_date=? AND {col} IS NULL",
            (stat_date,)).fetchone()[0]
        return nulls / total
    if t == 'distribution':
        col = metric['column']
        df = pd.read_sql_query(
            f"SELECT {col} AS v, COUNT(*) AS c FROM {table} WHERE stat_date=? GROUP BY {col}",
            conn, params=(stat_date,))
        total = df['c'].sum()
        if total == 0:
            return {}
        return (df.set_index('v')['c'] / total).to_dict()
    raise ValueError(f'unknown metric type {t}')

def _history(conn, metric, stat_date, window_days):
    start = (datetime.strptime(stat_date, '%Y-%m-%d') - timedelta(days=window_days)).strftime('%Y-%m-%d')
    dates = [r[0] for r in conn.execute(
        "SELECT DISTINCT stat_date FROM snapshot WHERE stat_date < ? AND stat_date >= ? "
        "ORDER BY stat_date", (stat_date, start)).fetchall()]
    series = []
    for d in dates:
        try:
            series.append(_compute_metric_on(conn, d, metric, 'snapshot'))
        except Exception as e:
            log.warning(f'history calc failed for {d} {metric["name"]}: {e}')
    return series

def _detect(metric, current, history, cfg):
    if metric['type'] in ('count', 'null_rate'):
        if len(history) < 3:
            return {'anomaly': False, 'reason': 'No enough samples', 'current': current}
        vals = [float(v) for v in history if v is not None]
        mu = statistics.mean(vals)
        sd = statistics.pstdev(vals) if len(vals) > 1 else 0.0
        if sd == 0:
            return {'anomaly': abs(current - mu) > 0.1 * max(abs(mu), 1),
                    'mean': mu, 'std': sd, 'current': current, 'reason': 'std=0'}
        z = (current - mu) / sd
        return {'anomaly': abs(z) > cfg['sigma_threshold'],
                'z': z, 'mean': mu, 'std': sd, 'current': current}

    if metric['type'] == 'distribution':
        if not history:
            return {'anomaly': False, 'reason': 'Cold startup no history', 'current': current}
        if all(all(v == 0 for v in h.values()) for h in history):
            return {'anomaly': False, 'reason': 'Cold startup null history', 'current': current}

        keys = set(current.keys()) | {k for h in history for k in h.keys()}
        diffs = {}
        for k in keys:
            cur = current.get(k, 0.0)
            hist = [h.get(k, 0.0) for h in history]
            mu = statistics.mean(hist) if hist else 0.0
            diffs[k] = {'current': cur, 'history_mean': mu, 'diff': cur - mu}
        max_diff = max((abs(v['diff']) for v in diffs.values()), default=0.0)
        return {'anomaly': max_diff > cfg['distribution_diff_threshold'],
                'max_diff': max_diff, 'diffs': diffs}

    return {'anomaly': False, 'reason': f'unknown type {metric["type"]}'}

def _write_quality_anomaly(stat_date, results):
    if not results:
        return
    df = pd.DataFrame(results)
    with get_conn() as conn:
        with conn:
            conn.execute("DELETE FROM quality_anomaly WHERE stat_date=?", (stat_date,))
            df.to_sql('quality_anomaly', conn, if_exists='append', index=False)

def _write_pending(stat_date, blocked, reason):
    now = datetime.now(timezone.utc).isoformat()
    status = 'blocked' if blocked else 'passed'
    with get_conn() as conn:
        with conn:
            conn.execute(
                "INSERT OR REPLACE INTO pending_publish "
                "(stat_date, audit_status, block_reason, audit_at) VALUES (?,?,?,?)",
                (stat_date, status, reason if blocked else None, now))

def run(stat_date):
    cfg = load_rules()['anomaly_detection']

    rec = run_record_rules(stat_date, table='staging_snapshot')
    bat = run_batch_rules(stat_date, table='staging_snapshot')
    error_rules = [k for k, v in {**rec, **bat}.items()
                   if v.get('severity') == 'error'
                   and (v.get('count', 0) > 0 or v.get('violated'))]

    anomaly_results = []
    block_metrics = set(cfg.get('block_metrics', []))
    block_anomaly = []
    if cfg.get('enabled'):
        with get_conn() as conn:
            for m in cfg['metrics']:
                try:
                    cur = _compute_metric_on(conn, stat_date, m, 'staging_snapshot')
                    hist = _history(conn, m, stat_date, cfg['window_days'])
                    det = _detect(m, cur, hist, cfg)
                    anomaly_results.append({
                        'stat_date': stat_date,
                        'metric_name': m['name'],
                        'metric_type': m['type'],
                        'current_value': json.dumps(cur, ensure_ascii=False, default=str),
                        'anomaly': int(det['anomaly']),
                        'detail': json.dumps(det, ensure_ascii=False, default=str),
                    })
                    if det['anomaly'] and m['name'] in block_metrics:
                        block_anomaly.append(m['name'])
                    if det['anomaly']:
                        log.warning(f'quality anomaly {stat_date} {m["name"]}: {det}')
                except Exception as e:
                    log.error(f'anomaly detect {m["name"]} failed: {e}')

    _write_quality_anomaly(stat_date, anomaly_results)

    blocked = bool(error_rules) or bool(block_anomaly)
    reason = json.dumps({'error_rules': error_rules,
                         'block_anomaly': block_anomaly}, ensure_ascii=False)
    _write_pending(stat_date, blocked, reason)
    if blocked:
        log.error(f'AUDIT BLOCKED {stat_date}: {reason}. Waiting for override.')
    else:
        log.info(f'AUDIT PASSED {stat_date}: error_rules={error_rules}, '
                 f'anomaly_metrics={[r["metric_name"] for r in anomaly_results if r["anomaly"]]}')
    return not blocked
