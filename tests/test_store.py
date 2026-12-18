import json

import pytest

from core.models import validate_event
from core.store import EventStore, StoreError


def make_event(title, date, start=None, location=None, source="manual"):
    return validate_event(
        {
            "title": title,
            "date": date,
            "start": start,
            "location": location,
            "evidence": "依据" if source == "ai" else None,
        },
        source=source,
        require_evidence=(source == "ai"),
    )


def test_add_persist_and_reload(tmp_path):
    path = tmp_path / "schedule.json"
    store = EventStore(path)
    event = store.add_one(make_event("交实验报告", "2026-12-28", "23:59"))

    assert path.exists()
    assert not path.with_name(path.name + ".tmp").exists()
    loaded = EventStore(path).list()
    assert [item.id for item in loaded] == [event.id]
    assert loaded[0].title == "交实验报告"


def test_events_sorted_by_date_and_start(tmp_path):
    store = EventStore(tmp_path / "schedule.json")
    store.add_one(make_event("晚一点", "2026-12-25", "16:00"))
    store.add_one(make_event("没有时间", "2026-12-25"))
    store.add_one(make_event("早一天", "2026-12-24", "09:00"))

    assert [event.title for event in store.list()] == ["早一天", "晚一点", "没有时间"]


def test_search_title_and_location(tmp_path):
    store = EventStore(tmp_path / "schedule.json")
    store.add_one(make_event("高数期中考试", "2026-12-25", location="A203"))
    store.add_one(make_event("实验报告截止", "2026-12-28", location="学习委员"))

    assert [event.title for event in store.list("高数")] == ["高数期中考试"]
    assert [event.title for event in store.list("a203")] == ["高数期中考试"]
    assert [event.title for event in store.list("不存在")] == []


def test_delete(tmp_path):
    store = EventStore(tmp_path / "schedule.json")
    event = store.add_one(make_event("临时日程", "2026-12-25"))
    assert store.delete(event.id) is True
    assert store.list() == []
    assert store.delete(event.id) is False


def test_add_many_skips_duplicates_case_insensitively(tmp_path):
    store = EventStore(tmp_path / "schedule.json")
    store.add_one(make_event("Test", "2026-12-25", "10:00"))

    added, duplicates = store.add_many(
        [
            make_event("test", "2026-12-25", "10:00"),  # 重复
            make_event("Test", "2026-12-25", "11:00"),  # 时间不同，不重复
        ]
    )
    assert [event.title for event in added] == ["Test"]
    assert duplicates == 1
    assert len(store.list()) == 2


def test_corrupted_file_raises_store_error(tmp_path):
    path = tmp_path / "schedule.json"
    path.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(StoreError):
        EventStore(path).list()


def test_invalid_event_in_file_raises_store_error(tmp_path):
    path = tmp_path / "schedule.json"
    path.write_text(
        json.dumps(
            [
                {
                    "id": "bad",
                    "title": "坏日期",
                    "date": "2026-02-30",
                    "source": "manual",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    with pytest.raises(StoreError):
        EventStore(path).list()
