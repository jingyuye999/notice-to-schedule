import pytest

from core.models import (
    MAX_LOCATION,
    MAX_NOTE,
    MAX_TITLE,
    ValidationError,
    event_from_dict,
    validate_event,
)


def raw_event(**overrides):
    data = {
        "title": "高数期中考试",
        "date": "2026-12-25",
        "start": "14:00",
        "end": "16:00",
        "location": "A203",
        "note": "请提前 10 分钟到场",
    }
    data.update(overrides)
    return data


def test_manual_event_valid():
    event = validate_event(raw_event())
    assert event.title == "高数期中考试"
    assert event.date == "2026-12-25"
    assert event.start == "14:00"
    assert event.end == "16:00"
    assert event.location == "A203"
    assert event.source == "manual"
    assert event.id


def test_title_whitespace_and_optional_empty_fields():
    event = validate_event(
        raw_event(title="  高数  ", start="", end=" ", location="  ", note="")
    )
    assert event.title == "高数"
    assert event.start is None
    assert event.end is None
    assert event.location is None
    assert event.note is None


@pytest.mark.parametrize("title", ["", "   ", "a" * (MAX_TITLE + 1)])
def test_title_boundaries(title):
    with pytest.raises(ValidationError):
        validate_event(raw_event(title=title))


def test_title_at_limit_is_allowed():
    event = validate_event(raw_event(title="a" * MAX_TITLE))
    assert len(event.title) == MAX_TITLE


@pytest.mark.parametrize(
    "bad_date",
    ["2026-02-30", "2027-02-29", "2026-13-01", "2026-00-10", "2026-1-1", "2026/12/25"],
)
def test_invalid_dates(bad_date):
    with pytest.raises(ValidationError):
        validate_event(raw_event(date=bad_date))


@pytest.mark.parametrize("good_date", ["2028-02-29", "2026-12-25", "2020-01-01"])
def test_valid_dates(good_date):
    event = validate_event(raw_event(date=good_date))
    assert event.date == good_date


@pytest.mark.parametrize("bad_time", ["24:00", "23:60", "9:00", "14:0", "14:00:00"])
def test_invalid_times(bad_time):
    with pytest.raises(ValidationError):
        validate_event(raw_event(start=bad_time))


def test_end_before_or_equal_start():
    with pytest.raises(ValidationError):
        validate_event(raw_event(start="16:00", end="14:00"))
    with pytest.raises(ValidationError):
        validate_event(raw_event(start="14:00", end="14:00"))


def test_optional_text_limits():
    with pytest.raises(ValidationError):
        validate_event(raw_event(location="x" * (MAX_LOCATION + 1)))
    with pytest.raises(ValidationError):
        validate_event(raw_event(note="x" * (MAX_NOTE + 1)))


def test_unknown_fields_are_not_stored():
    event = validate_event(raw_event(extra="should be ignored", answer=9))
    assert not hasattr(event, "extra")
    assert "answer" not in event.to_dict()
    assert "extra" not in event.to_dict()


def test_ai_event_requires_evidence():
    with pytest.raises(ValidationError):
        validate_event(
            raw_event(),
            source="ai",
            require_evidence=True,
        )


def test_ai_event_with_evidence_is_valid():
    event = validate_event(
        raw_event(evidence="12月25日 14:00 高数期中考试"),
        source="ai",
        require_evidence=True,
    )
    assert event.source == "ai"
    assert event.evidence == "12月25日 14:00 高数期中考试"


def test_event_from_dict_preserves_id_and_revalidates():
    event = event_from_dict(
        {
            "id": "abc123",
            "title": "交实验报告",
            "date": "2026-12-28",
            "source": "manual",
        }
    )
    assert event.id == "abc123"
    with pytest.raises(ValidationError):
        event_from_dict(
            {
                "id": "x",
                "title": "坏日期",
                "date": "2026-02-30",
                "source": "manual",
            }
        )


def test_date_range_boundaries():
    assert validate_event(raw_event(date="2020-01-01")).date == "2020-01-01"
    assert validate_event(raw_event(date="2100-12-31")).date == "2100-12-31"
    with pytest.raises(ValidationError):
        validate_event(raw_event(date="2019-12-31"))
    with pytest.raises(ValidationError):
        validate_event(raw_event(date="2101-01-01"))


def test_optional_text_exact_limits_allowed():
    event = validate_event(
        raw_event(
            location="x" * MAX_LOCATION,
            note="x" * MAX_NOTE,
        )
    )
    assert len(event.location) == MAX_LOCATION
    assert len(event.note) == MAX_NOTE