"""Tests for state transitions, loss of contact and restart."""

import pytest

from custom_components.candy_home.cycle import Cycle, Reading, Retry, View, local_interval


def test_time_is_not_a_start_signal():
    cycle = Cycle()
    assert cycle.advance(Reading("ready", 9000), 0) == View("ready", 0)
    assert cycle.advance(Reading("ready", 9000), 60) == View("ready", 0)
    assert cycle.advance(Reading("running", 1800), 300).percent == 0
    for now in range(315, 1200, 15):
        cycle.advance(Reading("running", 2100 - now), now)
    halfway = cycle.advance(Reading("running", 900), 1200)
    assert halfway == View("running", 50, 15, "1970-01-01T00:35:00+00:00")
    assert cycle.advance(Reading("running", 1620), 1260).percent == 50
    assert cycle.advance(Reading("running", 0), 1800).percent == 99
    assert cycle.advance(Reading("finished"), 1801) == View("finished", 100)
    assert cycle.advance(Reading("off"), 1830) == View("off", 0)


def test_pause_excludes_wall_time():
    c = Cycle()
    c.advance(Reading("running", 120), 0)
    assert c.advance(Reading("running", 60), 60).percent == 50
    assert c.advance(Reading("paused"), 60) == View("paused", 50, 1)
    assert c.advance(Reading("paused"), 300).percent == 50
    assert c.advance(Reading("running", 60), 360).percent == 50
    assert c.advance(Reading("running", 30), 390).percent == 75


def test_missing_time_and_errors():
    cycle = Cycle()
    assert cycle.advance(Reading("running"), 1000).percent is None
    assert cycle.advance(Reading("running", 0), 1002).percent is None
    assert cycle.advance(Reading("error"), 1003) == View("error", None)
    assert cycle.advance(Reading("finished"), 1004) == View("off", 0)


def test_sticky_finished_and_restart():
    c = Cycle()
    assert c.advance(Reading("finished"), 0).state == "off"
    c.advance(Reading("running", 1800), 30)
    c.advance(Reading("running", 1200), 630)
    checkpoint = c.snapshot()
    restored = Cycle.restore(checkpoint, 660)
    assert restored.advance(Reading("running", 1170), 660).percent == 35
    assert not Cycle.restore(checkpoint, 2000).active
    assert not Cycle.restore({"last_state": "running", "elapsed": "bad"}, 10).active
    assert restored.advance(Reading("finished"), 670).percent == 100
    assert restored.advance(Reading("finished"), 730).state == "finished"
    assert restored.advance(Reading("ready", 600), 790).percent == 0
    assert not restored.snapshot()


def test_completed_during_long_unobserved_period_is_not_a_fresh_finish():
    c = Cycle()
    c.advance(Reading("running", 300), 0)
    assert c.advance(Reading("finished"), 4000).state == "off"


def test_pause_without_observed_start_cannot_signal_completion():
    c = Cycle()
    assert c.advance(Reading("paused", 1500), 0).percent is None
    assert not c.active
    assert c.advance(Reading("finished"), 60).state == "off"


@pytest.mark.parametrize("seconds", [60, 61, 135])
def test_short_outage_replays(seconds):
    c = Cycle()
    c.advance(Reading("running", 600), 0)
    c.advance(Reading("running", 300), 300)
    failure = Retry()
    for instant in range(310, 310 + seconds, 15):
        wait, expired, warn = failure.failure(instant, 1)
        assert not expired and not warn and wait >= 1
        assert c.view(stale=True) == View("running", 50, 5, None, True)
    failure.clear()
    result = c.advance(Reading("running", 300 - seconds), 300 + seconds)
    assert not result.stale and result.percent >= 50


def test_retry_schedule_warns_once_and_recovers():
    f = Retry()
    assert [f.failure(t, 1) for t in (0, 15, 45, 105)] == [
        (15, False, False),
        (30, False, False),
        (60, False, False),
        (75, False, False),
    ]
    assert f.failure(180, 1) == (240, True, True)
    assert f.failure(420, 1) == (300, True, False)
    f.clear()
    assert f.failure(430, 60) == (60, False, False)
    assert f.failure(610, 60)[2]


def test_intervals():
    assert [local_interval(s) for s in ("off", "ready", "running", "paused", "finished")] == [
        60,
        30,
        15,
        30,
        60,
    ]
