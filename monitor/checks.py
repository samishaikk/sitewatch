import json
import os
import socket
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from http.cookiejar import CookieJar
from urllib.parse import urlparse

OFFERCHECK_URL = os.environ.get("OFFERCHECK_URL", "https://offercheck.duckdns.org")
FLATPROOF_URL = os.environ.get("FLATPROOF_URL", "https://flatproof.duckdns.org")
TIMEOUT = 10

CANARY_MESSAGE = (
    "MONITOR TEST MESSAGE. You are selected, no interview needed. "
    "Earn Rs 3000 daily by liking YouTube videos. "
    "Pay Rs 2000 registration fee to start. Reply immediately, slots are limited."
)
INPUT_TYPE = "text"


@dataclass
class Result:
    name: str
    ok: bool
    ms: int
    reason: str = ""


def fetch(url, method="GET", body=None, opener=None):
    headers = {"User-Agent": "SiteWatch/1.0"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"

    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    open_url = opener.open if opener else urllib.request.urlopen
    try:
        with open_url(request, timeout=TIMEOUT) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


# Offer Check
def offercheck_health():
    status, _ = fetch(f"{OFFERCHECK_URL}/health/")
    return "" if status == 200 else f"health returned {status}"


def offercheck_home():
    status, text = fetch(f"{OFFERCHECK_URL}/")
    if status != 200:
        return f"home page returned {status}"
    if "Offer Check" not in text:
        return "home page loaded but 'Offer Check' is missing"
    return ""


def offercheck_scan():
    body = {"input_type": INPUT_TYPE, "content": CANARY_MESSAGE}
    status, text = fetch(f"{OFFERCHECK_URL}/api/scans/", method="POST", body=body)
    if status != 202:
        return f"scan was not accepted: {status}"
    scan_id = json.loads(text)["id"]

    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        time.sleep(2)
        status, text = fetch(f"{OFFERCHECK_URL}/api/scans/{scan_id}/")
        if status != 200:
            return f"reading the scan returned {status}"
        scan = json.loads(text)
        if scan["status"] == "failed":
            return "scan failed in the worker"
        if scan["status"] == "done":
            if scan["score"] < 60:
                return f"the test scam scored only {scan['score']}"
            return ""
    return "scan did not finish in 30 seconds (is the worker running?)"


# FlatProof
def flatproof_health():
    status, text = fetch(f"{FLATPROOF_URL}/api/health")
    if status != 200:
        return f"health returned {status}"
    if json.loads(text).get("database") != "ok":
        return "database is not ok"
    return ""


def flatproof_page_refresh():
    status, text = fetch(f"{FLATPROOF_URL}/flats/1")
    if status != 200 or 'id="root"' not in text:
        return f"/flats/1 did not return the React page ({status})"
    return ""


def flatproof_login():
    email = os.environ.get("MONITOR_EMAIL")
    password = os.environ.get("MONITOR_PASSWORD")
    if not email or not password:
        return "MONITOR_EMAIL or MONITOR_PASSWORD is not set"

    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    status, _ = fetch(f"{FLATPROOF_URL}/api/auth/login", "POST", {"email": email, "password": password}, opener)
    if status != 200:
        return f"login returned {status}"

    status, text = fetch(f"{FLATPROOF_URL}/api/auth/me", opener=opener)
    if status != 200 or json.loads(text).get("email") != email.lower():
        return f"/api/auth/me did not return the monitor account ({status})"

    fetch(f"{FLATPROOF_URL}/api/auth/logout", "POST", opener=opener)
    return ""


# HTTPS certificates
def days_until_cert_expires(url):
    host = urlparse(url).hostname
    context = ssl.create_default_context()
    with socket.create_connection((host, 443), timeout=TIMEOUT) as sock:
        with context.wrap_socket(sock, server_hostname=host) as tls:
            cert = tls.getpeercert()
    expires = ssl.cert_time_to_seconds(cert["notAfter"])
    return int((expires - time.time()) // 86400)


def certificate_check(url):
    days = days_until_cert_expires(url)
    return "" if days >= 14 else f"certificate expires in {days} days"


def offercheck_certificate():
    return certificate_check(OFFERCHECK_URL)


def flatproof_certificate():
    return certificate_check(FLATPROOF_URL)


CHECKS = {
    "offercheck_health": offercheck_health,
    "offercheck_home": offercheck_home,
    "offercheck_scan": offercheck_scan,
    "offercheck_certificate": offercheck_certificate,
    "flatproof_health": flatproof_health,
    "flatproof_page_refresh": flatproof_page_refresh,
    "flatproof_login": flatproof_login,
    "flatproof_certificate": flatproof_certificate,
}


def run_check(name, check):
    start = time.monotonic()
    try:
        reason = check()
    except Exception as error:  # a network error or bad JSON counts as a failed check, not a crash
        reason = f"{type(error).__name__}: {error}"
    ms = int((time.monotonic() - start) * 1000)
    return Result(name=name, ok=(reason == ""), ms=ms, reason=reason)