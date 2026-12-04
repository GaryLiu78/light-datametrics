PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS staging_snapshot (
    stat_date TEXT NOT NULL,
    id INTEGER NOT NULL,
    as_time TEXT,
    ae_time TEXT,
    status INTEGER,
    duration INTEGER,
    volume INTEGER,
    cid INTEGER,
    pid INTEGER,
    trigger INTEGER,
    source_table TEXT,
    is_valid INTEGER,
    is_cross_day INTEGER,
    et_missing INTEGER,
    duration_mismatch INTEGER,
    PRIMARY KEY (stat_date, rid)
);
CREATE INDEX IF NOT EXISTS idx_staging_snapshot_ch ON staging_snapshot(stat_date, cid);

CREATE TABLE IF NOT EXISTS snapshot (
    stat_date TEXT NOT NULL,
    rid INTEGER NOT NULL,
    as_time TEXT,
    ae_time TEXT,
    status INTEGER,
    duration INTEGER,
    volume INTEGER,
    cid INTEGER,
    pid INTEGER,
    trigger INTEGER,
    source_table TEXT,
    is_valid INTEGER,
    is_cross_day INTEGER,
    et_missing INTEGER,
    duration_mismatch INTEGER,
    PRIMARY KEY (stat_date, rid)
);
CREATE INDEX IF NOT EXISTS idx_snapshot_ch ON snapshot(stat_date, cid);
CREATE INDEX IF NOT EXISTS idx_snapshot_trigger ON snapshot(stat_date, trigger);

CREATE TABLE IF NOT EXISTS concurrency_minute (
    stat_date TEXT NOT NULL,
    minute TEXT NOT NULL,
    trigger_type TEXT NOT NULL,
    concurrency INTEGER,
    PRIMARY KEY (stat_date, minute, trigger_type)
);

CREATE TABLE IF NOT EXISTS write_rate_minute (
    stat_date TEXT NOT NULL,
    minute TEXT NOT NULL,
    trigger_type TEXT NOT NULL,
    write_rate_mbps REAL,
    PRIMARY KEY (stat_date, minute, trigger_type)
);

CREATE TABLE IF NOT EXISTS concurrency_daily (
    stat_date TEXT NOT NULL,
    trigger TEXT NOT NULL,
    peak INTEGER,
    peak_time TEXT,
    avg REAL,
    peak_avg_ratio REAL,
    valid_count INTEGER,
    partial_count INTEGER,
    partial_rate REAL,
    PRIMARY KEY (stat_date, trigger)
);

CREATE TABLE IF NOT EXISTS write_rate_daily (
    stat_date TEXT NOT NULL,
    trigger TEXT NOT NULL,
    peak_mbps REAL,
    peak_time TEXT,
    avg_mbps REAL,
    total_mb REAL,
    PRIMARY KEY (stat_date, trigger_type)
);

CREATE TABLE IF NOT EXISTS baseline_7x24 (
    metric TEXT NOT NULL,
    weekday INTEGER NOT NULL,
    hour INTEGER NOT NULL,
    avg REAL,
    p95 REAL,
    max REAL,
    sample_count INTEGER,
    anomaly_ratio REAL,
    confidence TEXT,
    updated_at TEXT,
    PRIMARY KEY (metric, weekday, hour)
);

CREATE TABLE IF NOT EXISTS baseline_daytype (
    metric TEXT NOT NULL,
    day_type TEXT NOT NULL,
    hour INTEGER NOT NULL,
    avg REAL,
    p95 REAL,
    max REAL,
    sample_count INTEGER,
    updated_at TEXT,
    PRIMARY KEY (metric, day_type, hour)
);

CREATE TABLE IF NOT EXISTS daily_bucket (
    stat_date TEXT NOT NULL,
    metric TEXT NOT NULL,
    weekday INTEGER NOT NULL,
    hour INTEGER NOT NULL,
    value REAL,
    PRIMARY KEY (stat_date, metric, weekday, hour)
);

CREATE TABLE IF NOT EXISTS anomaly_candidate (
    stat_date TEXT NOT NULL,
    metric TEXT NOT NULL,
    weekday INTEGER,
    hour INTEGER,
    actual_value REAL,
    baseline_p95 REAL,
    ratio REAL,
    flag TEXT,
    is_candidate_day INTEGER,
    PRIMARY KEY (stat_date, metric, weekday, hour)
);

CREATE TABLE IF NOT EXISTS anomaly_day (
    date TEXT PRIMARY KEY,
    confirmed_by TEXT,
    confirmed_at TEXT,
    note TEXT
);

CREATE TABLE IF NOT EXISTS pending_publish (
    stat_date TEXT PRIMARY KEY,
    audit_status TEXT NOT NULL,
    block_reason TEXT,
    audit_at TEXT,
    overridden_by TEXT,
    overridden_at TEXT,
    override_note TEXT,
    published_at TEXT
);

CREATE TABLE IF NOT EXISTS quality_anomaly (
    stat_date TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    metric_type TEXT,
    current_value TEXT,
    anomaly INTEGER,
    detail TEXT,
    PRIMARY KEY (stat_date, metric_name)
);
