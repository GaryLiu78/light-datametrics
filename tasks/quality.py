import json
import logging
from config import CONF_DIR
from db import get_conn

log = logging.getLogger('quality')

def load_rules():
    with open(CONF_DIR / 'quality_rules.json', encoding='utf-8') as f:
        return json.load(f)

def _run_sql_rule(conn, rule, stat_date, table):
    sql = f"SELECT COUNT(*) FROM {table} WHERE stat_date=? AND ({rule['expr']})"
    return conn.execute(sql, (stat_date,)).fetchone()[0]

def _run_intersection_rule(conn, rule, stat_date, table):
    sql = f"""SELECT COUNT(*) FROM (
        SELECT {rule['col_a']} FROM {table}
        WHERE stat_date=? AND {rule['filter_a']}
        INTERSECT
        SELECT {rule['col_b']} FROM {table}
        WHERE stat_date=? AND {rule['filter_b']}
    )"""
    return conn.execute(sql, (stat_date, stat_date)).fetchone()[0]

def _run_ratio_rule(conn, rule, stat_date, table):
    num = conn.execute(
        f"SELECT COUNT(*) FROM {table} WHERE stat_date=? AND ({rule['numerator']})",
        (stat_date,)).fetchone()[0]
    den = conn.execute(
        f"SELECT COUNT(*) FROM {table} WHERE stat_date=? AND ({rule['denominator']})",
        (stat_date,)).fetchone()[0]
    return num, den, (num / den if den else 0.0)

def run_record_rules(stat_date, table='snapshot'):
    rules = load_rules()['record_rules']
    results = {}
    with get_conn() as conn:
        for r in rules:
            try:
                n = _run_sql_rule(conn, r, stat_date, table)
                results[r['id']] = {'count': n, 'severity': r['severity'], 'desc': r['desc']}
            except Exception as e:
                results[r['id']] = {'count': -1, 'severity': 'error',
                                    'desc': f'{r["desc"]} (Failed: {e})'}
    return results

def run_batch_rules(stat_date, table='snapshot'):
    rules = load_rules()['batch_rules']
    results = {}
    with get_conn() as conn:
        for r in rules:
            try:
                if r['type'] == 'sql':
                    n = _run_sql_rule(conn, r, stat_date, table)
                    results[r['id']] = {'value': n, 'violated': n > 0,
                                        'severity': r['severity'], 'desc': r['desc']}
                elif r['type'] == 'intersection':
                    n = _run_intersection_rule(conn, r, stat_date, table)
                    results[r['id']] = {'value': n, 'violated': n > 0,
                                        'severity': r['severity'], 'desc': r['desc']}
                elif r['type'] == 'ratio':
                    num, den, ratio = _run_ratio_rule(conn, r, stat_date, table)
                    results[r['id']] = {'value': ratio, 'numerator': num, 'denominator': den,
                                        'violated': ratio > r['threshold'],
                                        'severity': r['severity'], 'desc': r['desc'],
                                        'threshold': r['threshold']}
                else:
                    results[r['id']] = {'value': None, 'violated': True, 'severity': 'error',
                                        'desc': f'{r["desc"]} (Unknown type {r["type"]})'}
            except Exception as e:
                results[r['id']] = {'value': None, 'violated': True, 'severity': 'error',
                                    'desc': f'{r["desc"]} (Failed: {e})'}
    return results

def evaluate(stat_date, table='snapshot'):
    rec = run_record_rules(stat_date, table)
    bat = run_batch_rules(stat_date, table)
    merged = {**rec, **bat}
    errors = [k for k, v in merged.items()
              if v.get('severity') == 'error'
              and (v.get('count', 0) > 0 or v.get('violated'))]
    if errors:
        log.error(f'quality {stat_date} table={table}: error-level violations: {errors}')
    log.info(f'quality {stat_date} table={table}: record={rec}, batch={bat}')
    return {'record': rec, 'batch': bat, 'error_rules': errors}
