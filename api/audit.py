import json
import logging
import time
from datetime import datetime, timezone
from starlette.middleware.base import BaseHTTPMiddleware

log = logging.getLogger('api_audit')

class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        start = time.time()
        response = await call_next(request)
        latency_ms = int((time.time() - start) * 1000)

        api_key = request.headers.get('x-api-key', '')
        masked = (api_key[:8] + '...') if len(api_key) > 8 else '***'

        record = {
            'ts': datetime.now(timezone.utc).isoformat(),
            'path': request.url.path,
            'query': dict(request.query_params),
            'status': response.status_code,
            'latency_ms': latency_ms,
            'api_key': masked,
            'row_count': getattr(request.state, 'row_count', None),
        }
        log.info(json.dumps(record, ensure_ascii=False))
        return response
