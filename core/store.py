"""单文件 JSON 存储。

选择 JSON 文件而不是数据库，是规格里的范围决定：
单用户、数据量小、重启不丢即可。少一个部件，少一类 bug。
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import threading

from .models import Event, event_from_dict, sort_key


class StoreError(RuntimeError):
    """数据文件损坏或无法写入。"""


class EventStore:
    def __init__(self, path: str | os.PathLike[str]):
        self.path = Path(path)
        self._lock = threading.Lock()

    def _read(self) -> list[Event]:
        if not self.path.exists():
            return []
        text = self.path.read_text(encoding="utf-8").strip()
        if not text:
            return []
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as exc:
            raise StoreError("日程数据文件损坏，无法读取") from exc
        if not isinstance(raw, list):
            raise StoreError("日程数据文件格式错误：顶层必须是数组")
        events: list[Event] = []
        for index, item in enumerate(raw):
            try:
                events.append(event_from_dict(item))
            except Exception as exc:
                raise StoreError(f"日程数据第 {index + 1} 条不合法：{exc}") from exc
        return events

    def _write(self, events: list[Event]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            [event.to_dict() for event in events],
            ensure_ascii=False,
            indent=2,
        )
        # 同目录的固定临时文件 + 原子替换，避免写到一半留下半个文件。
        tmp_path = self.path.with_name(self.path.name + ".tmp")
        tmp_path.write_text(payload, encoding="utf-8")
        os.replace(tmp_path, self.path)

    def list(self, q: str | None = None) -> list[Event]:
        with self._lock:
            events = self._read()
        events.sort(key=sort_key)
        if q:
            needle = q.casefold()
            events = [
                event
                for event in events
                if needle in event.title.casefold()
                or (event.location and needle in event.location.casefold())
            ]
        return events

    def add_one(self, event: Event) -> Event:
        with self._lock:
            events = self._read()
            events.append(event)
            self._write(events)
        return event

    def add_many(self, new_events: list[Event]) -> tuple[list[Event], int]:
        """批量入库，跳过 title+date+start 相同的重复项。"""
        with self._lock:
            events = self._read()
            existing = {
                (item.title.casefold(), item.date, item.start or "") for item in events
            }
            added: list[Event] = []
            duplicates = 0
            for event in new_events:
                key = (event.title.casefold(), event.date, event.start or "")
                if key in existing:
                    duplicates += 1
                    continue
                events.append(event)
                existing.add(key)
                added.append(event)
            if added:
                self._write(events)
        return added, duplicates

    def delete(self, event_id: str) -> bool:
        with self._lock:
            events = self._read()
            remaining = [event for event in events if event.id != event_id]
            if len(remaining) == len(events):
                return False
            self._write(remaining)
            return True
