#!/bin/bash
# Usage: export.sh <ssh_host> <ssh_user> <ssh_key> <conn_str> <sql_file> <remote_out> <local_out> <remote_log>
set -euo pipefail

SSH_HOST=$1
SSH_USER=$2
SSH_KEY=$3
CONN=$4
SQL_FILE=$5
REMOTE_OUT=$6
LOCAL_OUT=$7
REMOTE_LOG=$8

TMP_SQL="/tmp/export_$$_$(basename "$SQL_FILE")"
TMP_LOG="$REMOTE_LOG"

SSH_OPTS="-i $SSH_KEY -o StrictHostKeyChecking=no -o ConnectTimeout=15"

cleanup() {
    ssh $SSH_OPTS "$SSH_USER@$SSH_HOST" \
        "rm -f '$TMP_SQL' '$TMP_LOG'" >/dev/null 2>&1 || true
}
trap cleanup EXIT

scp -q $SSH_OPTS "$SQL_FILE" "$SSH_USER@$SSH_HOST:$TMP_SQL"

ssh $SSH_OPTS "$SSH_USER@$SSH_HOST" \
    "chown '$TMP_SQL' && chmod 640 '$TMP_SQL'"
ssh $SSH_OPTS "$SSH_USER@$SSH_HOST" \
    "timeout 600 SQLCLIENT -S -L $CONN @$TMP_SQL < /dev/null > $TMP_LOG 2>&1"
REMOTE_LINES=$(ssh $SSH_OPTS "$SSH_USER@$SSH_HOST" \
    "wc -l < '$REMOTE_OUT' 2>/dev/null || echo 0")
if [ "$REMOTE_LINES" -eq 0 ]; then
    echo "ERROR: remote spool $REMOTE_OUT is empty or missing" >&2
    ssh $SSH_OPTS "$SSH_USER@$SSH_HOST" "tail -50 '$TMP_LOG'" >&2 || true
    exit 1
fi
scp -q $SSH_OPTS "$SSH_USER@$SSH_HOST:$REMOTE_OUT" "$LOCAL_OUT"
ssh $SSH_OPTS "$SSH_USER@$SSH_HOST" "ls -l '$REMOTE_OUT'" >/dev/null 2>&1 || true

echo "OK: $LOCAL_OUT ($REMOTE_LINES lines)"
