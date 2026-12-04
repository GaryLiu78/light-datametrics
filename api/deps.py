import json
import sqlite3
import time
from collections import defaultdict, deque
from pathlib import Path
from fastapi import Header, HTTPException, Request
from config import CONF_DIR, DB_PATH

API_KEYS_FILE = CONF_DIR / 'api_keys.json'

_rate_windows = defaultdict(deque)

def _load_keys():
    return json.loads(API_KEYS_FILE.read_text(encoding='utf-8'))['keys']

def verify_api_key(x_api_key: str = Header(default='')):
    keys = _load_keys()
    if x_api_key not in keys:
        raise HTTPException(status_code=401, detail='invalid api key')
    return {'key': x_api_key, 'name': keys[x_api_key]['name'],
            'rate_limit_per_min': keys[x_api_key]['rate_limit_per_min']}

def check_rate_limit(client: dict):
    limit = client['rate_limit_per_min']
    now = time.time()
    window = _rate_windows[client['key']]
    while window and window[0] < now - 60:
        window.popleft()
    if len(window) >= limit:
        raise HTTPException(status_code=429, detail=f'rate limit {limit}/min exceeded')
    window.append(now)

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA synchronous=NORMAL')
    conn.execute('PRAGMA busy_timeout=5000')
    try:
        yield conn
    finally:
        conn.close()
