import logging
import shutil
from datetime import datetime, timezone
import pandas as pd
from config import STAGING_DIR, STAGING_ARCHIVE
from db import get_conn

log = logging.getLogger('l1c_publish')

def run(stat_date, allow_blocked=False):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT audit_status, published_at FROM pending_publish WHERE stat_date=?",
            (stat_date,)).fetchone()
        if not row:
            raise RuntimeError(f'no audit record for {stat_date}, run l1b_audit first')
        status, published_at = row
        if published_at:
            log.warning(f'{stat_date} already published at {published_at}, skip')
            return
        if status == 'blocked' and not allow_blocked:
            raise RuntimeError(f'{stat_date} is blocked, need override first')

        staging = pd.read_sql_query(
            "SELECT * FROM staging_snapshot WHERE stat_date=?", conn, params=(stat_date,))
        if staging.empty:
            raise RuntimeError(f'no staging data for {stat_date}')

        with conn:
            conn.execute("DELETE FROM snapshot WHERE stat_date=?", (stat_date,))
            staging.to_sql('snapshot', conn, if_exists='append', index=False)
            conn.execute("DELETE FROM staging_snapshot WHERE stat_date=?", (stat_date,))
            conn.execute(
                "UPDATE pending_publish SET published_at=? WHERE stat_date=?",
                (datetime.now(timezone.utc).isoformat(), stat_date))

    src = STAGING_DIR / f'{stat_date}.csv'
    if src.exists():
        STAGING_ARCHIVE.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(STAGING_ARCHIVE / f'{stat_date}.csv'))
        log.info(f'archived staging csv: {stat_date}.csv')

    log.info(f'PUBLISHED {stat_date} to snapshot ({len(staging)} rows), staging cleared')
