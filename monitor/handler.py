from datetime import datetime, timezone

from monitor import store
from monitor.checks import CHECKS, run_check

HOURLY = {"flatproof_login"}
DAILY = {"offercheck_certificate", "flatproof_certificate"}


def checks_due(now, run_all=False):
    due = []
    for name in CHECKS:
        if run_all:
            due.append(name)
        elif name in DAILY:
            if now.hour == 3 and now.minute < 15:
                due.append(name)
        elif name in HOURLY:
            # the first run of every hour
            if now.minute < 15:
                due.append(name)
        else:
            due.append(name)
    return due


def lambda_handler(event, context):
    event = event or {}
    now = datetime.now(timezone.utc)
    checked_at = now.isoformat(timespec="seconds")

    results = []
    for name in checks_due(now, run_all=bool(event.get("run_all"))):
        result = run_check(name, CHECKS[name])
        store.save_result(result, checked_at)
        results.append(result)

    failed = [result.name for result in results if not result.ok]
    print(f"ran {len(results)} checks, {len(failed)} failed: {failed}")
    return {"checked_at": checked_at, "ran": len(results), "failed": failed}