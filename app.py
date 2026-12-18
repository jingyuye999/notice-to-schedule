"""通知转日程：Flask 入口。

app.py 只负责 HTTP 路由、参数解析和错误映射；
校验在 core/models.py，存储在 core/store.py，模型调用在 core/llm.py。
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from core.llm import (
    LLMError,
    LLMNotConfigured,
    ModelOutputError,
    call_llm,
    is_configured,
    parse_notice,
)
from core.models import (
    MAX_EVENTS,
    ValidationError,
    validate_event,
)
from core.store import EventStore, StoreError

load_dotenv(Path(__file__).resolve().parent / ".env")


def create_app(
    store: EventStore | None = None,
    llm: Callable[[str, str], str] | None = None,
) -> Flask:
    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.json.sort_keys = False

    if store is None:
        data_path = os.getenv("SCHEDULE_DATA_PATH", "").strip()
        store = EventStore(
            data_path or Path(__file__).resolve().parent / "data" / "schedule.json"
        )
    if llm is None:
        llm = call_llm

    app.extensions["store"] = store
    app.extensions["llm"] = llm

    def json_error(message: str, status: int):
        return jsonify({"error": message}), status

    @app.get("/")
    def index():
        return render_template("index.html", ai_configured=is_configured())

    @app.get("/api/config")
    def config():
        return jsonify({"ai_configured": is_configured()})

    @app.get("/api/events")
    def list_events():
        q = request.args.get("q", "").strip()
        if len(q) > 100:
            return json_error("搜索词不能超过 100 个字符", 400)
        events = app.extensions["store"].list(q or None)
        return jsonify({"events": [event.to_dict() for event in events]})

    @app.post("/api/events")
    def add_event():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return json_error("请求体必须是 JSON 对象", 400)
        try:
            event = validate_event(data, source="manual")
        except ValidationError as exc:
            return json_error(str(exc), 400)
        app.extensions["store"].add_one(event)
        return jsonify({"event": event.to_dict()}), 201

    @app.delete("/api/events/<event_id>")
    def delete_event(event_id: str):
        deleted = app.extensions["store"].delete(event_id)
        if not deleted:
            return json_error("日程不存在", 404)
        return "", 204

    @app.post("/api/parse")
    def parse():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return json_error("请求体必须是 JSON 对象", 400)
        try:
            accepted, rejected = parse_notice(
                data.get("text"),
                llm=app.extensions["llm"],
            )
        except ValidationError as exc:
            return json_error(str(exc), 400)
        except LLMNotConfigured as exc:
            return json_error(str(exc), 503)
        except ModelOutputError as exc:
            return json_error(str(exc), 502)
        except LLMError as exc:
            return json_error(str(exc), 502)
        return jsonify(
            {
                "accepted": [event.to_dict() for event in accepted],
                "rejected": rejected,
            }
        )

    @app.post("/api/events/confirm")
    def confirm_events():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return json_error("请求体必须是 JSON 对象", 400)
        raw_events = data.get("events")
        if not isinstance(raw_events, list) or not raw_events:
            return json_error("events 必须是非空数组", 400)
        if len(raw_events) > MAX_EVENTS:
            return json_error(f"一次最多确认 {MAX_EVENTS} 条", 400)

        events = []
        for index, raw in enumerate(raw_events):
            if not isinstance(raw, dict):
                return json_error(f"第 {index + 1} 条不是 JSON 对象", 400)
            source = raw.get("source", "ai")
            try:
                event = validate_event(
                    raw,
                    source=source,
                    require_evidence=(source == "ai"),
                )
            except ValidationError as exc:
                return json_error(f"第 {index + 1} 条不合法：{exc}", 400)
            events.append(event)

        added, duplicates = app.extensions["store"].add_many(events)
        return (
            jsonify(
                {
                    "added": [event.to_dict() for event in added],
                    "duplicates": duplicates,
                }
            ),
            201,
        )

    @app.errorhandler(StoreError)
    def handle_store_error(exc: StoreError):
        return json_error(str(exc), 500)

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=False)
