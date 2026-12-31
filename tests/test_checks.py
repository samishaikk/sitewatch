import pytest

from monitor import checks

OC = checks.OFFERCHECK_URL
FP = checks.FLATPROOF_URL


def fake_fetch(routes):
    def fetch(url, method="GET", body=None, opener=None):
        answer = routes.get(url)
        if answer is None:
            raise AssertionError(f"unexpected request: {method} {url}")
        if isinstance(answer, list):
            return answer.pop(0)
        return answer
    return fetch


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(checks.time, "sleep", lambda seconds: None)


# Offer Check
def test_offercheck_health_passes(monkeypatch):
    monkeypatch.setattr(checks, "fetch", fake_fetch({f"{OC}/health/": (200, "ok")}))
    assert checks.offercheck_health() == ""


def test_offercheck_health_fails_on_500(monkeypatch):
    monkeypatch.setattr(checks, "fetch", fake_fetch({f"{OC}/health/": (500, "error")}))
    assert checks.offercheck_health() == "health returned 500"


def test_offercheck_home_fails_without_title(monkeypatch):
    monkeypatch.setattr(checks, "fetch", fake_fetch({f"{OC}/": (200, "<html>something else</html>")}))
    assert "missing" in checks.offercheck_home()


def test_scan_passes_when_canary_scores_high(monkeypatch):
    routes = {
        f"{OC}/api/scans/": (202, '{"id": "abc"}'),
        f"{OC}/api/scans/abc/": [
            (200, '{"status": "processing", "score": null}'),
            (200, '{"status": "done", "score": 90}'),
        ],
    }
    monkeypatch.setattr(checks, "fetch", fake_fetch(routes))
    assert checks.offercheck_scan() == ""


def test_scan_fails_when_score_is_low(monkeypatch):
    routes = {
        f"{OC}/api/scans/": (202, '{"id": "abc"}'),
        f"{OC}/api/scans/abc/": (200, '{"status": "done", "score": 20}'),
    }
    monkeypatch.setattr(checks, "fetch", fake_fetch(routes))
    assert checks.offercheck_scan() == "the test scam scored only 20"


def test_scan_fails_when_worker_fails(monkeypatch):
    routes = {
        f"{OC}/api/scans/": (202, '{"id": "abc"}'),
        f"{OC}/api/scans/abc/": (200, '{"status": "failed", "score": null}'),
    }
    monkeypatch.setattr(checks, "fetch", fake_fetch(routes))
    assert checks.offercheck_scan() == "scan failed in the worker"


def test_scan_fails_when_not_accepted(monkeypatch):
    monkeypatch.setattr(checks, "fetch", fake_fetch({f"{OC}/api/scans/": (429, "slow down")}))
    assert checks.offercheck_scan() == "scan was not accepted: 429"


def test_scan_times_out_when_worker_never_finishes(monkeypatch):
    routes = {
        f"{OC}/api/scans/": (202, '{"id": "abc"}'),
        f"{OC}/api/scans/abc/": (200, '{"status": "pending", "score": null}'),
    }
    monkeypatch.setattr(checks, "fetch", fake_fetch(routes))
    # a fake clock that jumps 10 seconds every time it's read, so 30 seconds pass instantly
    clock = iter(range(0, 1000, 10))
    monkeypatch.setattr(checks.time, "monotonic", lambda: next(clock))
    assert "did not finish in 30 seconds" in checks.offercheck_scan()


# FlatProof
def test_flatproof_health_fails_when_database_is_down(monkeypatch):
    routes = {f"{FP}/api/health": (200, '{"status": "error", "database": "error"}')}
    monkeypatch.setattr(checks, "fetch", fake_fetch(routes))
    assert checks.flatproof_health() == "database is not ok"


def test_page_refresh_fails_without_react_page(monkeypatch):
    monkeypatch.setattr(checks, "fetch", fake_fetch({f"{FP}/flats/1": (404, "not found")}))
    assert "did not return the React page" in checks.flatproof_page_refresh()


def test_login_fails_without_credentials(monkeypatch):
    monkeypatch.delenv("MONITOR_EMAIL", raising=False)
    monkeypatch.delenv("MONITOR_PASSWORD", raising=False)
    assert checks.flatproof_login() == "MONITOR_EMAIL or MONITOR_PASSWORD is not set"


def test_login_fails_with_wrong_password(monkeypatch):
    monkeypatch.setenv("MONITOR_EMAIL", "monitor@example.com")
    monkeypatch.setenv("MONITOR_PASSWORD", "wrong")
    monkeypatch.setattr(checks, "fetch", fake_fetch({f"{FP}/api/auth/login": (401, "bad login")}))
    assert checks.flatproof_login() == "login returned 401"


def test_login_passes(monkeypatch):
    monkeypatch.setenv("MONITOR_EMAIL", "Monitor@Example.com")
    monkeypatch.setenv("MONITOR_PASSWORD", "right")
    routes = {
        f"{FP}/api/auth/login": (200, "{}"),
        f"{FP}/api/auth/me": (200, '{"email": "monitor@example.com"}'),
        f"{FP}/api/auth/logout": (204, ""),
    }
    monkeypatch.setattr(checks, "fetch", fake_fetch(routes))
    assert checks.flatproof_login() == ""


# certificates
def test_certificate_passes_with_30_days_left(monkeypatch):
    monkeypatch.setattr(checks, "days_until_cert_expires", lambda url: 30)
    assert checks.certificate_check(OC) == ""


def test_certificate_fails_with_5_days_left(monkeypatch):
    monkeypatch.setattr(checks, "days_until_cert_expires", lambda url: 5)
    assert checks.certificate_check(OC) == "certificate expires in 5 days"


def test_run_check_turns_a_crash_into_a_failed_result():
    def broken_check():
        raise ConnectionError("no route to host")

    result = checks.run_check("broken", broken_check)
    assert result.ok is False
    assert result.reason == "ConnectionError: no route to host"

def test_run_check_passes_when_reason_is_empty():
    result = checks.run_check("fine", lambda: "")
    assert result.ok is True
    assert result.name == "fine"