import os
import time

import boto3

TABLE_NAME = os.environ.get("RESULTS_TABLE", "sitewatch-results")
KEEP_DAYS = 30

_table = None


def get_table():
    global _table
    if _table is None:
        _table = boto3.resource("dynamodb").Table(TABLE_NAME)
    return _table


def save_result(result, checked_at):
    get_table().put_item(
        Item={
            "check_name": result.name,
            "checked_at": checked_at,
            "ok": result.ok,
            "ms": result.ms,
            "reason": result.reason,
            "expires_at": int(time.time()) + KEEP_DAYS * 86400,
        }
    )