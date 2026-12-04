import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Query, Request

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import LOGS
from api.audit import AuditMiddleware
from api.deps import verify_api_key, check_rate_limit, get_db
from api.models import DataResponse, Meta
from api.queries import query_concurrency_daily, query_baseline, query_anomalies

audit_logger = logging.getLogger('api_audit')
audit_logger.setLevel(logging.INFO)
fh = logging.FileHandler(LOGS / 'api_audit.log', encoding='utf-8')
fh.setFormatter(logging.Formatter('%(message)s'))
audit_logger.addHandler(fh)

app = FastAPI(title='Monitor API', version='v1')
app.add_middleware(AuditMiddleware)

METRIC_VERSION = 'concurrency_v1'

def _now():
    return datetime.now(timezone.utc).isoformat()

@app.get('/metrics/concurrency/daily', response_model=DataResponse)
def get_concurrency_daily(
    request: Request,
    start_date: str = Query(..., description='YYYY-MM-DD'),
    end_date: str = Query(..., description='YYYY-MM-DD'),
    trigger_type: str = Query(None, description='all / 0 / 1'),
    client: dict = Depends(verify_api_key),
    conn=Depends(get_db),
):
    check_rate_limit(client)
    rows = query_concurrency_daily(conn, start_date, end_date, trigger_type)
    request.state.row_count = len(rows)
    return {'data': rows, 'meta': {
        'query': {'start_date': start_date, 'end_date': end_date,
                  'trigger_type': trigger_type},
        'generated_at': _now(),
        'metric_version': METRIC_VERSION,
    }}


@app.get('/metrics/baseline', response_model=DataResponse)
def get_baseline(
    request: Request,
    metric: str = Query(..., description='concurrency / write_rate'),
    confidence: str = Query(None, description='normal / p90_fallback'),
    client: dict = Depends(verify_api_key),
    conn=Depends(get_db),
):
    check_rate_limit(client)
    rows = query_baseline(conn, metric, confidence)
    request.state.row_count = len(rows)
    return {'data': rows, 'meta': {
        'query': {'metric': metric, 'confidence': confidence},
        'generated_at': _now(),
        'metric_version': METRIC_VERSION,
    }}


@app.get('/metrics/anomalies', response_model=DataResponse)
def get_anomalies(
    request: Request,
    date: str = Query(..., description='YYYY-MM-DD'),
    flag: str = Query(None, description='high / low / normal'),
    client: dict = Depends(verify_api_key),
    conn=Depends(get_db),
):
    check_rate_limit(client)
    rows = query_anomalies(conn, date, flag)
    request.state.row_count = len(rows)
    return {'data': rows, 'meta': {
        'query': {'date': date, 'flag': flag},
        'generated_at': _now(),
        'metric_version': METRIC_VERSION,
    }}

@app.get('/health')
def health():
    return {'status': 'ok', 'ts': _now()}
