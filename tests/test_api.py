"""FastAPI adapter tests."""

from __future__ import annotations

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from temporal.api.app import create_app  # noqa: E402
from tests.helpers import day_end, day_range, day_start  # noqa: E402


@pytest.fixture
def client():
    return TestClient(create_app())


def test_parse_endpoint_documented_example(client):
    payload = {
        "text": "本周工作日里，把穿棕色上衣的人给我筛出来，一次拉20条。",
        "anchor": "2026-12-23T10:30:00+08:00",
        "timezone": "Asia/Shanghai",
        "language_hint": "zh",
        "country": "CN",
        "options": {"calendar_mode": "workday_only"},
    }
    response = client.post("/v1/temporal/parse", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["request_id"].startswith("req_")
    assert body["anchor_used"] == "2026-12-23 10:30:00"
    assert body["timezone"] == "Asia/Shanghai"
    result = body["results"][0]
    assert result["matched_text"] == "本周工作日"
    assert result["type"] == "range"
    assert result["start"] == day_start("2026-12-21")
    assert result["end"] == day_end("2026-12-25")
    assert result["granularity"] == "day"
    assert result["calendar_applied"]["mode"] == "workday_only"
    assert result["calendar_applied"]["country"] == "CN"


def test_parse_endpoint_second_range_with_filter_text(client):
    payload = {
        "text": "今天八点十分30秒到下午2点30分，把穿棕色上衣的人给我筛出来，一次拉20条。",
        "anchor": "2026-12-23T10:30:00+08:00",
        "timezone": "Asia/Shanghai",
        "language_hint": "zh",
        "country": "CN",
    }
    response = client.post("/v1/temporal/parse", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert len(body["results"]) == 1
    result = body["results"][0]
    assert result["matched_text"] == "今天八点十分30秒到下午2点30分"
    assert result["type"] == "range"
    assert result["start"] == "2026-12-23 08:10:30"
    assert result["end"] == "2026-12-23 14:30:00"
    assert result["granularity"] == "second"
    assert result["source"] == "zh.day_time_range"


def test_weekend_start_day_alias_maps_to_week_start_day(client):
    payload = {
        "text": "本周",
        "anchor": "2026-12-23T10:30:00+08:00",
        "options": {"weekend_start_day": "sunday"},
    }
    response = client.post("/v1/temporal/parse", json=payload)
    assert response.status_code == 200
    result = response.json()["results"][0]
    assert (result["start"], result["end"]) == day_range("2026-12-20", "2026-12-26")


@pytest.mark.parametrize(
    "payload,expected_status,expected_code",
    [
        ({"text": "ok", "timezone": "Mars/Olympus"}, 400, "INVALID_TIMEZONE"),
        ({"text": ""}, 400, "INVALID_TEXT"),
        ({"text": "ok", "country": "XX"}, 400, "UNSUPPORTED_COUNTRY"),
        ({"text": "ok", "anchor": "nope"}, 400, "INVALID_ANCHOR"),
        ({"text": "ok", "options": {"calendar_mode": "invalid"}}, 400, "INVALID_REQUEST"),
        ({"text": "ok", "options": {"max_results": 0}}, 400, "INVALID_REQUEST"),
        ({"text": "ok", "language_hint": "fr"}, 400, "INVALID_REQUEST"),
    ],
)
def test_validation_errors_return_400(client, payload, expected_status, expected_code):
    response = client.post("/v1/temporal/parse", json=payload)
    assert response.status_code == expected_status
    body = response.json()
    assert body["error"]["code"] == expected_code
    assert "message" in body["error"]


def test_frontend_index_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "Temporal NLU" in response.text
    assert "/static/styles.css" in response.text
    assert "/static/app.js" in response.text


def test_frontend_assets_are_served(client):
    script = client.get("/static/app.js")
    style = client.get("/static/styles.css")
    assert script.status_code == 200
    assert style.status_code == 200
    assert "runParse" in script.text
    assert ".result-card" in style.text
