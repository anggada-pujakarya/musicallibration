"""Decides whether a scheduled run has anything to do. Only the standard library, so the workflow can ask before installing anything.

GitHub has started scheduled runs 8 hours late or not at all since late November 2026. So one is asked for every hour of the day, and
whichever happens to start in the morning makes the list. All others stop here after a few seconds."""
import datetime as dt
import json
import sys

WIB = dt.timezone(dt.timedelta(hours=7))
START, LATEST = "06:20", "08:35"      # WIB. ListenBrainz closes a day at 07:00; from 08:35 on, a list is made without yesterday's file


def wanted(now):
    """The day today's list should be built on: yesterday, by the date in Jakarta."""
    return (now.astimezone(WIB).date() - dt.timedelta(days=1)).isoformat()


def late(now):
    return now.astimezone(WIB).strftime("%H:%M") >= LATEST


def reason_to_stop(now, today):
    """`today` is the published today.json. Returns None when there is work to do."""
    here = now.astimezone(WIB)
    if today.get("date") == here.date().isoformat() and today.get("newest_day", "") >= wanted(now):
        return "today's list is already up to date"
    if here.strftime("%H:%M") < START:
        return "it is too early, yesterday's numbers are not complete yet"
    return None


if __name__ == "__main__":
    try:
        published = json.load(sys.stdin)
    except ValueError:
        published = {}
    why = reason_to_stop(dt.datetime.now(dt.timezone.utc), published)
    print(f"Nothing to do: {why}." if why else "Go.", file=sys.stderr)
    print(f"go={'false' if why else 'true'}")
