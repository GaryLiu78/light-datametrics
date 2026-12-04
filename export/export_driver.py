import json
import shutil
import subprocess
import time
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from datetime import datetime, timezone, timedelta
from config import CONF, RAW, EXPORT_MAX_WORKERS, EXPORT_RETRY, EXPORT_RETRY_INTERVAL

log = logging.getLogger('export')
EXPORT_SH = Path(__file__).resolve().parent / 'export.sh'

def _load_conf():
    return json.loads(CONF.read_text(encoding='utf-8'))

def _yesterday_utc():
    now = datetime.now(timezone.utc)
    y = (now - timedelta(days=1)).date()
    start = datetime(y.year, y.month, y.day, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    return start.strftime('%Y%m%d%H%M%S'), end.strftime('%Y%m%d%H%M%S'), y.isoformat()

def _where_clause(time_type, start, end, column_map):
    src_start = column_map.get('as_time', 'as_time')
    src_end = column_map.get('ae_time', 'ae_time')
    if time_type == 'date':
        time_cond = (f"{src_start} < TO_DATE('{end}','YYYYMMDDHH24MISS') "
                     f"AND {src_end} > TO_DATE('{start}','YYYYMMDDHH24MISS')")
    else:
        time_cond = f"{src_start} < '{end}' AND {src_end} > '{start}'"
    return f'{time_cond} AND "TYPE" = 2'

def _build_sql(db, table_pattern, time_type, start, end, remote_out, columns, column_map):
    tables = [table_pattern.format(tbl=i) for i in range(1, db['table_count'] + 1)]
    where = _where_clause(time_type, start, end, column_map)

    def sel_col(c):
        src = column_map.get(c, c)
        if c in ('as_time', 'ae_time') and time_type == 'date':
            expr = f"TO_CHAR({src},'YYYYMMDDHH24MISS')"
        else:
            expr = src
        return expr if src == c else f'{expr} AS "{c}"'

    selects = []
    for t in tables:
        cols = ',\n  '.join(sel_col(c) for c in columns)
        selects.append(
            f"SELECT\n  {cols}\n"
            f"FROM {t}\n"
            f"WHERE {where}"
        )
    union = '\nUNION ALL\n'.join(selects)

    return f"""SET COLSEP '|'
SET FEEDBACK OFF
SET HEADING OFF
SET PAGESIZE 0
SET LINESIZE 32767
SET TRIMSPOOL ON
SET TERMOUT OFF
SPOOL {remote_out}
{union}
/
SPOOL OFF
EXIT
"""

def _fetch_remote_log(db, remote_log):
    try:
        r = subprocess.run(
            ['ssh', '-i', db['ssh_key'], '-q', '-o', 'StrictHostKeyChecking=no',
             '-o', 'ConnectTimeout=15',
             f"{db['ssh_user']}@{db['ssh_host']}", f"tail -50 {remote_log}"],
            capture_output=True, text=True, timeout=30)
        return r.stdout
    except Exception as e:
        return f'<failed to fetch remote log: {e}>'

def _export_one(db, kind, start, end, date_str, columns, column_map):
    prefix = 'rec' if kind == 'record' else 'del'
    pattern = db['rec_pattern'] if kind == 'record' else db['del_pattern']
    time_type = db['record_time_type'] if kind == 'record' else db['del_time_type']

    date_dir = RAW / date_str
    date_dir.mkdir(parents=True, exist_ok=True)
    local_out = date_dir / f'{prefix}_{db["lib"]}.dat'
    remote_out = f'/tmp/{prefix}_{db["lib"]}_{date_str}.dat'
    remote_log = f'/tmp/{prefix}_{db["lib"]}_{date_str}.log'
    sql_file = date_dir / f'{prefix}_{db["lib"]}.sql'

    sql = _build_sql(db, pattern, time_type, start, end, remote_out, columns, column_map)
    sql_file.write_text(sql, encoding='utf-8')

    for attempt in range(1, EXPORT_RETRY + 1):
        try:
            subprocess.run(
                ['bash', str(EXPORT_SH),
                 db['ssh_host'], db['ssh_user'], db['ssh_key'],
                 db['conn_str'], str(sql_file), remote_out, str(local_out),
                 remote_log],
                check=True, capture_output=True, text=True, timeout=900)
            lines = sum(1 for _ in open(local_out, encoding='utf-8', errors='ignore'))
            log.info(f'{prefix}_{db["lib"]} exported {lines} lines')
            return True
        except subprocess.CalledProcessError as e:
            remote_tail = _fetch_remote_log(db, remote_log)
            log.warning(f'{prefix}_{db["lib"]} attempt {attempt} failed: '
                        f'rc={e.returncode} stderr={e.stderr[-300:]} '
                        f'remote_log_tail={remote_tail[-500:]}')
        except Exception as e:
            log.warning(f'{prefix}_{db["lib"]} attempt {attempt} failed: {e}')
        if attempt < EXPORT_RETRY:
            time.sleep(EXPORT_RETRY_INTERVAL)

    log.error(f'{prefix}_{db["lib"]} export failed after {EXPORT_RETRY} attempts')
    return False


def run(date_str=None):
    conf = _load_conf()
    start, end, y = _yesterday_utc()
    date_str = date_str or y
    columns = conf['columns']
    column_map = conf.get('column_map', {})

    date_dir = RAW / date_str
    if date_dir.exists():
        shutil.rmtree(date_dir)
        log.info(f'cleared {date_dir} for idempotent re-export')
    date_dir.mkdir(parents=True, exist_ok=True)

    log.info(f'export for {date_str}, UTC range [{start}, {end}), '
             f'dbs={len(conf["databases"])}, columns={len(columns)}')

    tasks = [(db, kind) for db in conf['databases'] for kind in ('record', 'delete')]
    ok = 0
    with ThreadPoolExecutor(max_workers=EXPORT_MAX_WORKERS) as ex:
        futs = {ex.submit(_export_one, db, kind, start, end, date_str, columns, column_map):
                (db['lib'], kind) for db, kind in tasks}
        for f in as_completed(futs):
            lib, kind = futs[f]
            try:
                if f.result():
                    ok += 1
                else:
                    log.error(f'export failed: lib={lib} kind={kind}')
            except Exception as e:
                log.error(f'export exception: lib={lib} kind={kind}: {e}')

    if ok != len(tasks):
        raise RuntimeError(f'export incomplete: {ok}/{len(tasks)}')
    log.info(f'export done: {ok}/{len(tasks)} files')
