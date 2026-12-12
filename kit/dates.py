import csv
import datetime as dt
import io
from zoneinfo import ZoneInfo

from . import bounded, tool
from .data import table


@tool("timestamp-converter unix-timestamp", "1700000000")
@tool("week-number iso-8601-formatter relative-time age-calculator", "2000-01-01")
@tool(
    "date-difference working-days duration-calculator timecard",
    "2026-01-01T09:00",
    end="2026-01-02T17:30",
)
@tool("time-calculator", "01:30\n02:45")
@tool("add-days date-time-calculator", "2026-01-01", days="30", hours="0")
@tool("days-from-today", kind="generate", days="30")
@tool(
    "world-clock",
    kind="generate",
    zones="UTC America/Los_Angeles Europe/London Asia/Tokyo",
)
@tool(
    "timezone-converter",
    "2026-06-01T12:00",
    source="America/Los_Angeles",
    target="Europe/London",
)
def dates(k, t, p, o, d):
    from dateutil.relativedelta import relativedelta

    now = dt.datetime.now
    if k == "world-clock":
        return {
            z: now(ZoneInfo(z)).isoformat(timespec="seconds")
            for z in o["zones"].split()
        }
    if k == "time-calculator":
        mins = sum(int(a) * 60 + int(b) for a, b in (x.split(":") for x in t.split()))
        return f"{mins // 60}:{mins % 60:02}"
    if k == "days-from-today":
        return str(dt.date.today() + dt.timedelta(days=int(o["days"])))
    if k in ("timestamp-converter", "unix-timestamp") and t.lstrip("-").isdigit():
        return dt.datetime.fromtimestamp(
            int(t) / (1000 if len(t) >= 13 else 1), dt.UTC
        ).isoformat()
    a = dt.datetime.fromisoformat(t.strip())
    if k == "timezone-converter":
        return (
            a.replace(tzinfo=ZoneInfo(o["source"]))
            .astimezone(ZoneInfo(o["target"]))
            .isoformat()
        )
    if k == "relative-time":
        return str(a - now(a.tzinfo))
    if k == "week-number":
        return a.isocalendar().week
    if k == "age-calculator":
        r = relativedelta(now(a.tzinfo), a)
        return {"years": r.years, "months": r.months, "days": r.days}
    if k == "iso-8601-formatter":
        return a.isoformat()
    if "days" in o:
        return str(a + dt.timedelta(days=int(o["days"]), hours=int(o["hours"])))
    if "end" not in o:
        return int(a.timestamp())
    b = dt.datetime.fromisoformat(o["end"])
    if k == "working-days":
        from numpy import busday_count

        return int(busday_count(a.date(), b.date()))
    return {
        "duration": str(b - a),
        "hours": (b - a).total_seconds() / 3600,
        "days": (b - a).days,
    }


@tool("cron-parser cron-helper", "0 9 * * 1-5")
@tool(
    "cron-generator",
    kind="generate",
    minute="0",
    hour="9",
    day="*",
    month="*",
    weekday="1-5",
)
def cron(k, t, p, o, d):
    from croniter import croniter

    s = " ".join(o.values()) if o else t
    it = croniter(s, dt.datetime.now())
    return {"expression": s, "next": [str(it.get_next(dt.datetime)) for _ in range(5)]}


@tool("stopwatch", kind="interactive")
@tool("pomodoro-timer focus-timer", kind="interactive", seconds="1500")
@tool("countdown-timer timer", kind="interactive", seconds="300")
@tool("countdown-to-date", kind="interactive", target="2027-01-01T00:00")
def timer(k, t, p, o, d):
    if "target" in o:
        return max(
            0,
            int(
                dt.datetime.fromisoformat(o["target"]).timestamp()
                - dt.datetime.now().timestamp()
            ),
        )
    return bounded(o.get("seconds", 0), 0, 8640000)


cal = "BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//Toolbox//EN\nBEGIN:VEVENT\nUID:1\nDTSTAMP:20260101T120000Z\nDTSTART:20260201T120000Z\nSUMMARY:Lunch\nEND:VEVENT\nEND:VCALENDAR"


@tool("ics-to-csv ics-viewer ics-validator", cal)
@tool("ics-generator", "Lunch", start="2026-02-01T12:00", end="2026-02-01T13:00")
@tool("csv-to-ics", "summary,start,end\nLunch,2026-02-01T12:00,2026-02-01T13:00")
def ics(k, t, p, o, d):
    from uuid import uuid4

    from icalendar import Calendar, Event

    if k.startswith("ics-") and k != "ics-generator":
        c = Calendar.from_ical(t)
        rows = []
        for e in c.walk("VEVENT"):
            if k == "ics-validator" and (
                e.errors or not all(x in e for x in ("UID", "DTSTAMP", "DTSTART"))
            ):
                raise ValueError("Missing or invalid event fields")
            rows.append(
                [
                    str(e.get("SUMMARY", "")),
                    e.decoded("DTSTART").isoformat(),
                    e.decoded("DTEND").isoformat() if "DTEND" in e else "",
                ]
            )
        if k == "ics-validator":
            if not c.get("VERSION") or not c.get("PRODID"):
                raise ValueError("Missing calendar fields")
            return f"Parsed {len(rows)} events"
        return (
            table([["summary", "start", "end"], *rows]) if k.endswith("csv") else rows
        )
    c = Calendar()
    c.add("version", "2.0")
    c.add("prodid", "-//Toolbox//EN")
    for row in (
        csv.DictReader(io.StringIO(t)) if k == "csv-to-ics" else [dict(summary=t, **o)]
    ):
        e = Event()
        e.add("uid", str(uuid4()))
        e.add("dtstamp", dt.datetime.now(dt.UTC))
        e.add("summary", row["summary"])
        for name in ("start", "end"):
            if row.get(name):
                e.add("dt" + name, dt.datetime.fromisoformat(row[name]))
        c.add_component(e)
    (d / "calendar.ics").write_bytes(c.to_ical())
