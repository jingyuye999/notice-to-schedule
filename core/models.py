"""日程的数据结构与校验规则。

这个模块是纯 Python：不 import Flask，不访问网络、不读环境变量。
这样可以在测试里直接验证边界，也方便以后替换存储或接口。
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
import re
import uuid

MAX_TITLE = 50
MAX_LOCATION = 50
MAX_NOTE = 200
MAX_NOTICE = 5000
MAX_EVENTS = 20
MAX_EVIDENCE = 500

MIN_DATE = date(2020, 1, 1)
MAX_DATE = date(2100, 12, 31)

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class ValidationError(ValueError):
    """用户输入或模型输出不符合规格。"""


@dataclass
class Event:
    id: str
    title: str
    date: str
    start: str | None = None
    end: str | None = None
    location: str | None = None
    note: str | None = None
    evidence: str | None = None
    source: str = "manual"

    def to_dict(self) -> dict:
        return asdict(self)


def _required_text(value: object, field: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field}必须是文字")
    value = value.strip()
    if not value:
        raise ValidationError(f"{field}不能为空")
    if len(value) > max_length:
        raise ValidationError(f"{field}不能超过 {max_length} 个字符")
    return value


def _optional_text(value: object, field: str, max_length: int) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationError(f"{field}必须是文字")
    value = value.strip()
    if not value:
        return None
    if len(value) > max_length:
        raise ValidationError(f"{field}不能超过 {max_length} 个字符")
    return value


def validate_date(value: object) -> str:
    if not isinstance(value, str) or not _DATE_RE.fullmatch(value):
        raise ValidationError("日期格式必须是 YYYY-MM-DD")
    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValidationError(f"日期不存在：{value}") from exc
    if not MIN_DATE <= parsed <= MAX_DATE:
        raise ValidationError(f"日期必须在 {MIN_DATE} 到 {MAX_DATE} 之间")
    return value


def validate_time(value: object, field: str = "时间") -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationError(f"{field}必须是 HH:MM")
    value = value.strip()
    if not value:
        return None
    if not _TIME_RE.fullmatch(value):
        raise ValidationError(f"{field}格式必须是 HH:MM（00:00–23:59）")
    return value


def validate_event(
    raw: object,
    *,
    source: str = "manual",
    require_evidence: bool = False,
    event_id: str | None = None,
) -> Event:
    """把一条外部输入变成经过校验的 Event。

    不认识的字段一律忽略，避免把模型返回的额外内容带进存储。
    """
    if not isinstance(raw, dict):
        raise ValidationError("日程必须是 JSON 对象")
    if source not in ("manual", "ai"):
        raise ValidationError("source 必须是 manual 或 ai")

    title = _required_text(raw.get("title"), "标题", MAX_TITLE)
    date_value = validate_date(raw.get("date"))
    start = validate_time(raw.get("start"), "开始时间")
    end = validate_time(raw.get("end"), "结束时间")
    if start and end and end <= start:
        raise ValidationError("结束时间必须晚于开始时间")

    location = _optional_text(raw.get("location"), "地点", MAX_LOCATION)
    note = _optional_text(raw.get("note"), "备注", MAX_NOTE)
    evidence = _optional_text(raw.get("evidence"), "依据", MAX_EVIDENCE)
    if require_evidence and not evidence:
        raise ValidationError("AI 结果必须包含原文依据 evidence")

    if event_id is not None:
        if not isinstance(event_id, str) or not event_id.strip():
            raise ValidationError("id 不合法")
        event_id = event_id.strip()
    else:
        event_id = uuid.uuid4().hex

    return Event(
        id=event_id,
        title=title,
        date=date_value,
        start=start,
        end=end,
        location=location,
        note=note,
        evidence=evidence,
        source=source,
    )


def event_from_dict(raw: object) -> Event:
    """从存储文件读回一条日程，并重新做一遍校验。"""
    if not isinstance(raw, dict):
        raise ValidationError("日程数据必须是 JSON 对象")
    source = raw.get("source", "manual")
    return validate_event(
        raw,
        source=source,
        require_evidence=(source == "ai"),
        event_id=raw.get("id"),
    )


def sort_key(event: Event) -> tuple[str, str, str]:
    return (event.date, event.start or "99:99", event.title.casefold())
