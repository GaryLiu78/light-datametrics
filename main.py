import argparse
import logging
from datetime import datetime, timezone, timedelta

from config import LOGS
from export import export_driver
from tasks import (l1_staging, l1b_audit, l1c_publish,
                   l2a_concurrency, l2b_write_rate,
                   l3a_daily, l3b_tidal, l3c_write_daily, l3d_write_tidal,
                   l4_anomaly, l5_report, maintenance)
from db import integrity_check

def setup_log(task):
    logging.basicConfig(
        filename=LOGS / f'{task}.log', level=logging.INFO,
        format='%(asctime)s %(levelname)s %(name)s %(message)s')
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(name)s %(message)s'))
    logging.getLogger().addHandler(console)

def _default_date():
    return (datetime.now(timezone.utc) - timedelta(days=1)).strftime('%Y-%m-%d')

def run_downstream(stat_date):
    l2a_concurrency.run(stat_date)
    l2b_write_rate.run(stat_date)
    l3a_daily.run(stat_date)
    l3b_tidal.run_daily(stat_date)
    l3c_write_daily.run(stat_date)
    l3d_write_tidal.run_daily(stat_date)
    l4_anomaly.run(stat_date)
    l5_report.run(stat_date)

def run_daily(stat_date):
    log = logging.getLogger('main')
    export_driver.run(stat_date)
    l1_staging.run(stat_date)
    passed = l1b_audit.run(stat_date)
    if not passed:
        log.error(
            f'{stat_date} audit blocked; downstream paused. '
            f'Review pending_publish, then run '
            f'`python scripts/override_publish.py --date {stat_date} --by <name>` '
            f'and `python main.py --task downstream --date {stat_date}`')
        return
    l1c_publish.run(stat_date)
    run_downstream(stat_date)
    log.info(f'{stat_date} daily pipeline completed')

def run_baseline():
    log = logging.getLogger('main')
    ic = integrity_check()
    log.info(f'integrity_check: {ic}')
    if ic != 'ok':
        log.error('DB integrity check failed, abort baseline')
        return
    l3b_tidal.run_baseline()
    l3d_write_tidal.run_baseline()
    log.info('baseline updated')

def run_report(stat_date):
    log = logging.getLogger('main')
    l5_report.run(stat_date)
    log.info(f'{stat_date} report regenerated')

if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--date')
    p.add_argument('--task', default='daily',
                   choices=['daily', 'downstream', 'baseline', 'cleanup', 'report'])
    a = p.parse_args()
    setup_log(a.task)

    if a.task == 'daily':
        run_daily(a.date or _default_date())
    elif a.task == 'downstream':
        run_downstream(a.date or _default_date())
    elif a.task == 'baseline':
        run_baseline()
    elif a.task == 'cleanup':
        maintenance.cleanup_staging_archive()
    elif a.task == 'report':
        run_report(a.date or _default_date())
  
