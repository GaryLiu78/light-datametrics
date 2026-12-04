import sqlite3
def query_concurrency_daily(conn, start_date, end_date, trigger_type=None):
    sql = ("SELECT stat_date, trigger, peak, peak_time, avg, peak_avg_ratio, "
           "valid_count, partial_count, partial_rate FROM concurrency_daily "
           "WHERE stat_date BETWEEN ? AND ?")
    params = [start_date, end_date]
    if trigger_type:
        sql += " AND trigger_type=?"
        params.append(trigger_type)
    sql += " ORDER BY stat_date, trigger_type"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]

def query_baseline(conn, metric, confidence=None):
    sql = ("SELECT metric, weekday, hour, avg, p95, max, sample_count, "
           "anomaly_ratio, confidence, updated_at FROM baseline_7x24 WHERE metric=?")
    params = [metric]
    if confidence:
        sql += " AND confidence=?"
        params.append(confidence)
    sql += " ORDER BY weekday, hour"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]

def query_anomalies(conn, date, flag=None):
    sql = ("SELECT stat_date, metric, weekday, hour, actual_value, baseline_p95, "
           "ratio, flag, is_candidate_day FROM anomaly_candidate WHERE stat_date=?")
    params = [date]
    if flag:
        sql += " AND flag=?"
        params.append(flag)
    sql += " ORDER BY weekday, hour"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]
