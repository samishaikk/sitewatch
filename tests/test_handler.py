from datetime import datetime, timezone

from monitor import handler
from monitor.checks import Result


def at(hour, minute):
    return datetime(2027, 1, 1, hour, minute, tzinfo=timezone.utc)

def test_normal_run_has_only_the_fast_checks():
    due = handler.checks_due(at(10, 20))
    assert "offercheck_health" in due
    assert "flatproof_login" not in due
    assert "flatproof_certificate" not in due

def test_first_run_of_the_hour_adds_login():
    due = handler.checks_due(at(10, 5))
    assert "flatproof_login" in due
    assert "flatproof_certificate" not in due

def test_daily_run_adds_certificates():
    due = handler.checks_due(at(3, 5))
    assert "offercheck_certificate" in due
    assert "flatproof_certificate" in due

def test_run_all_runs_everything():
    assert len(handler.checks_due(at(10, 20), run_all=True)) == len(handler.CHECKS)

def test_handler_saves_every_result_and_reports_failures(monkeypatch):
    def fake_run_check(name, check):
        if name == "offercheck_scan":
            return Result(name, False, 5, "scan failed in the worker")
        return Result(name, True, 5)

    saved = []
    monkeypatch.setattr(handler, "run_check", fake_run_check)
    monkeypatch.setattr(handler.store, "save_result", lambda result, checked_at: saved.append(result))

    response = handler.lambda_handler({"run_all": True}, None)

    assert response["ran"] == len(handler.CHECKS)
    assert response["failed"] == ["offercheck_scan"]
    assert len(saved) == len(handler.CHECKS)