import logging
from datetime import datetime, timezone, timedelta
from config import STAGING_ARCHIVE, STAGING_ARCHIVE_RETAIN_DAYS

log = logging.getLogger('maintenance')

def cleanup_staging_archive():
    if not STAGING_ARCHIVE.exists():
        return
    cutoff = (datetime.now(timezone.utc)
              - timedelta(days=STAGING_ARCHIVE_RETAIN_DAYS)).date()
    removed = 0
    for f in STAGING_ARCHIVE.glob('*.csv'):
        try:
            d = datetime.strptime(f.stem, '%Y-%m-%d').date()
        except ValueError:
            continue
        if d < cutoff:
            f.unlink()
            removed += 1
    log.info(f'staging archive cleanup: removed {removed} files older than {cutoff}')
