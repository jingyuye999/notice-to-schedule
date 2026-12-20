import json

import pytest

from app import create_app
from core.llm import LLMError
from core.store import EventStore

NOTICE = "12月25日 14:00 高数期中考试，地点 A203，请提前10分钟到场。"


def manual_payload(**overrides):
    data = {
        "title": "高数期中考试",
        "date": "2026-12-25",
        "start": "14:00",
        "end": "16:00",
        "location": "A203",
        "note": "提前10分钟到场",
    }
    data.update(overrides)
    return data


@pytest.fixture
def client(tmp_path, monkeypatch):
    for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    app = create_app(store=EventStore(tmp_path / "schedule.json"))
    app.config.update(TESTING=True)
    with app.test_client() as test_client:
        yield test_client


@pytest.fixture
def fake_llm():
    payload = {
        "events": [
            {
                "title": "高数期中考试",
                "date": "2026-12-25",
                "start": "14:00",
                "end": None,
                "location": "A203",
                "evidence": "12月25日 14:00 高数期中考试，地点 A203",
            },
            {
                "title": "AI 编造的日程",
                "date": "2026-12-31",
                "start": None,
                "end": None,
                "location": None,
                "evidence": "原文里没有这句话",
            },
        ]
    }

    def fake(system, user):
        return json.dumps(payload, ensure_ascii=False)

    return fake


def make_client(tmp_path, llm):
    app = create_app(store=EventStore(tmp_path / "schedule.json"), llm=llm)
    app.config.update(TESTING=True)
    return app.test_client()


def test_index_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "通知转日程" in response.get_data(as_text=True)


def test_manual_add_list_search_delete(client):
    response = client.post("/api/events", json=manual_payload())
    assert response.status_code == 201
    event = response.get_json()["event"]
    assert event["source"] == "manual"
    assert event["title"] == "高数期中考试"

    listed = client.get("/api/events").get_json()["events"]
    assert [item["id"] for item in listed] == [event["id"]]

    searched = client.get("/api/events?q=高数").get_json()["events"]
    assert len(searched) == 1
    searched_location = client.get("/api/events?q=a203").get_json()["events"]
    assert len(searched_location) == 1

    deleted = client.delete(f"/api/events/{event['id']}")
    assert deleted.status_code == 204
    assert client.get("/api/events").get_json()["events"] == []
    assert client.delete(f"/api/events/{event['id']}").status_code == 404


def test_invalid_manual_add_returns_400(client):
    response = client.post("/api/events", json=manual_payload(date="2026-02-30"))
    assert response.status_code == 400
    assert "日期" in response.get_json()["error"]
    assert client.get("/api/events").get_json()["events"] == []


def test_manual_works_without_key(client):
    response = client.post("/api/events", json=manual_payload())
    assert response.status_code == 201
    assert len(client.get("/api/events").get_json()["events"]) == 1


def test_parse_returns_503_without_config(client):
    response = client.post("/api/parse", json={"text": NOTICE})
    assert response.status_code == 503
    assert "AI 未配置" in response.get_json()["error"]


def test_config_endpoint_reports_env(client, monkeypatch):
    assert client.get("/api/config").get_json()["ai_configured"] is False
    monkeypatch.setenv("LLM_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    assert client.get("/api/config").get_json()["ai_configured"] is True


def test_parse_does_not_save(tmp_path, fake_llm):
    client = make_client(tmp_path, fake_llm)
    response = client.post("/api/parse", json={"text": NOTICE})
    assert response.status_code == 200
    data = response.get_json()
    assert len(data["accepted"]) == 1
    assert len(data["rejected"]) == 1
    assert client.get("/api/events").get_json()["events"] == []


def test_confirm_saves_only_selected(tmp_path):
    def fake(system, user):
        payload = {
            "events": [
                {
                    "title": "高数期中考试",
                    "date": "2026-12-25",
                    "start": "14:00",
                    "end": None,
                    "location": "A203",
                    "evidence": "12月25日 14:00",
                },
                {
                    "title": "交实验报告",
                    "date": "2026-12-28",
                    "start": "23:59",
                    "end": None,
                    "location": None,
                    "evidence": "12月28日 23:59",
                },
            ]
        }
        return json.dumps(payload, ensure_ascii=False)

    client = make_client(tmp_path, fake)
    notice = "12月25日 14:00 高数期中考试，地点 A203；12月28日 23:59 交实验报告。"
    accepted = client.post("/api/parse", json={"text": notice}).get_json()["accepted"]
    assert len(accepted) == 2

    response = client.post("/api/events/confirm", json={"events": accepted[:1]})
    assert response.status_code == 201
    assert len(response.get_json()["added"]) == 1
    assert len(client.get("/api/events").get_json()["events"]) == 1


def test_confirm_dedupes(tmp_path, fake_llm):
    client = make_client(tmp_path, fake_llm)
    accepted = client.post("/api/parse", json={"text": NOTICE}).get_json()["accepted"]
    first = client.post("/api/events/confirm", json={"events": accepted})
    second = client.post("/api/events/confirm", json={"events": accepted})
    assert first.status_code == 201
    assert second.status_code == 201
    assert len(first.get_json()["added"]) == 1
    assert second.get_json()["added"] == []
    assert second.get_json()["duplicates"] == 1
    assert len(client.get("/api/events").get_json()["events"]) == 1


def test_confirm_invalid_does_not_partial_save(client):
    events = [
        manual_payload(source="manual"),
        manual_payload(title="坏日期", date="2026-02-30", source="manual"),
    ]
    response = client.post("/api/events/confirm", json={"events": events})
    assert response.status_code == 400
    assert client.get("/api/events").get_json()["events"] == []


def test_parse_model_error_returns_502(tmp_path):
    def fake(system, user):
        raise LLMError("模型调用失败")

    client = make_client(tmp_path, fake)
    response = client.post("/api/parse", json={"text": NOTICE})
    assert response.status_code == 502
    assert "模型" in response.get_json()["error"]


def test_parse_non_json_returns_502(tmp_path):
    client = make_client(tmp_path, lambda system, user: "这不是 JSON")
    response = client.post("/api/parse", json={"text": NOTICE})
    assert response.status_code == 502
    assert "JSON" in response.get_json()["error"]


def test_confirm_rejects_more_than_20_events(client):
    events = [
        manual_payload(
            title=f"考试{i}",
            start=None,
            end=None,
            source="manual",
        )
        for i in range(21)
    ]
    response = client.post("/api/events/confirm", json={"events": events})
    assert response.status_code == 400
    assert "最多" in response.get_json()["error"]
    assert client.get("/api/events").get_json()["events"] == []

