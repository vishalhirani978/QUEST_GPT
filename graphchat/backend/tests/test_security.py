"""Run while the app is running: admin routes need a login."""
import pytest
import requests

BASE = "http://127.0.0.1:8000"


@pytest.fixture(autouse=True)
def server_must_run():
    try:
        requests.get(BASE, timeout=3)
    except requests.ConnectionError:
        pytest.skip("Start the app first")


@pytest.mark.parametrize("method, path, body", [
    ("get", "/admin/types", None),
    ("post", "/admin/types/entity", {"name": "bad name!"}),
    ("get", "/admin/api/nodes?type=Course", None),
    ("delete", "/admin/api/node?id=does-not-exist", None),
])
def test_admin_needs_login(method, path, body):
    for headers in ({}, {"Authorization": "Bearer fake-token"}):
        r = requests.request(method, BASE + path, json=body, headers=headers, timeout=10)
        assert r.status_code == 401


def test_very_long_question_is_rejected():
    r = requests.post(BASE + "/chat", json={"question": "a" * 2001}, timeout=10)
    assert r.status_code == 422