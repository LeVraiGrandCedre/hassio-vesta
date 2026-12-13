from datetime import datetime
from zoneinfo import ZoneInfo

from eeproperty.api import latest_use, monthly_summary, parse_activity


def test_parse_activity_from_real_api_shape():
    raw = {
        "date": "2026-01-15T17:49:04.675",
        "command": "1",
        "activity": "Utilisation",
        "machine": "Lave-linge 1",
        "duration": 2040,
        "cost": 95,
        "balance": 1000,
    }

    activity = parse_activity(raw)

    assert activity.date == datetime(2026, 1, 15, 17, 49, 4, 675000, ZoneInfo("Europe/Zurich"))
    assert activity.command == "1"
    assert activity.machine == "Lave-linge 1"
    assert activity.duration == 2040
    assert activity.cost_cents == 95
    assert activity.balance_cents == 1000


def test_monthly_summary_only_counts_current_month_cycles():
    def activity(date, cost, command="1"):
        return parse_activity({
            "date": date,
            "command": command,
            "activity": "Utilisation",
            "machine": "Lave-linge 1",
            "duration": 1800,
            "cost": cost,
            "balance": 1000,
        })

    activities = [
        activity("2026-01-15T17:49:04.675", 95),
        activity("2026-01-15T16:15:27.164", 85),
        activity("2025-12-27T10:10:06.879", 95),
    ]

    summary = monthly_summary(
        activities,
        datetime(2026, 1, 15, 18, 0, tzinfo=ZoneInfo("Europe/Zurich")),
    )

    assert summary.cost_cents == 180
    assert summary.cycle_count == 2


def test_latest_use_ignores_non_cycle_entries():
    def activity(date, command):
        return parse_activity({
            "date": date,
            "command": command,
            "activity": "Utilisation",
            "machine": "Lave-linge 1",
            "duration": 1800,
            "cost": 95,
            "balance": 1000,
        })

    latest = latest_use([
        activity("2026-01-15T16:15:27.164", "1"),
        activity("2026-01-15T17:49:04.675", "1"),
        activity("2026-01-15T18:00:00.000", "17"),
    ])

    assert latest is not None
    assert latest.date.isoformat() == "2026-01-15T17:49:04.675000+01:00"


def test_monthly_summary_ignores_non_cycle_entries_for_cost_and_count():
    def activity(date, cost, command):
        return parse_activity({
            "date": date,
            "command": command,
            "activity": "Autre",
            "machine": None,
            "duration": None,
            "cost": cost,
            "balance": 1000,
        })

    activities = [
        activity("2026-01-15T17:49:04.675", 95, "1"),
        activity("2026-01-10T09:00:00.000", 500, "17"),
    ]

    summary = monthly_summary(
        activities,
        datetime(2026, 1, 15, 18, 0, tzinfo=ZoneInfo("Europe/Zurich")),
    )

    assert summary.cost_cents == 95
    assert summary.cycle_count == 1
