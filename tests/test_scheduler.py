from datetime import datetime, timezone

from autoanime.services.scheduler import (
    due_actions, ist_now, next_run,
)


def test_next_run_rolls_to_next_day():
    # 2026-01-01 19:00 UTC = 2026-01-02 00:30 IST → target is exactly now → next day
    now = datetime(2026, 1, 1, 19, 0, tzinfo=timezone.utc)
    nxt = next_run(now, 0, 30)
    assert nxt == datetime(2026, 1, 2, 19, 0, tzinfo=timezone.utc)


def test_next_run_same_day():
    # 2026-01-01 18:00 UTC = 23:30 IST → 00:30 IST is 19:00 UTC same day
    now = datetime(2026, 1, 1, 18, 0, tzinfo=timezone.utc)
    assert next_run(now, 0, 30) == datetime(2026, 1, 1, 19, 0, tzinfo=timezone.utc)


def test_ist_now_offset():
    now = datetime(2026, 1, 1, 18, 31, tzinfo=timezone.utc)
    local = ist_now(now)
    assert (local.hour, local.minute) == (0, 1)
    assert local.date().isoformat() == "2026-01-02"


def test_due_actions_once_per_day():
    state = {}
    before = datetime(2026, 1, 1, 18, 55, tzinfo=timezone.utc)  # 00:25 IST Jan 2
    after = datetime(2026, 1, 1, 19, 5, tzinfo=timezone.utc)   # 00:35 IST Jan 2
    late = datetime(2026, 1, 1, 21, 0, tzinfo=timezone.utc)    # 02:30 IST Jan 2
    assert due_actions(before, state, send_schedule=True, restart=True) == []
    assert due_actions(after, state, send_schedule=True, restart=True) == ["schedule"]
    assert due_actions(after, state, send_schedule=True, restart=True) == []
    assert due_actions(late, state, send_schedule=True, restart=True) == ["restart"]
    assert due_actions(late, state, send_schedule=True, restart=True) == []


def test_due_actions_respects_switches():
    state = {}
    late = datetime(2026, 1, 1, 21, 0, tzinfo=timezone.utc)
    assert due_actions(late, state, send_schedule=False, restart=False) == []
