#!/usr/bin/env python3
import argparse, json, sys
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import List


## Helper functions
def parse_iso8601_utc(s):
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt

def fmt_iso8601_z(dt):
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


## model

@dataclass
class Entry:
    user: str
    start: datetime
    end: datetime


## base schedule
def generate_base_schedule(users, handover_start, interval_days, until):
    if not users:
        return []
    if interval_days <= 0:
        raise ValueError("handover_interval_days must be positive")
    out: List[Entry] = []
    step = timedelta(days=interval_days)
    i, cur = 0, handover_start
    while cur < until:
        nxt = cur + step
        out.append(Entry(
            user=users[i % len(users)],
            start=cur,
            end=nxt,
        ))
        i += 1
        cur = nxt
    return out

def main():
    ap = argparse.ArgumentParser(description="Render on call Incident Schedule")
    ap.add_argument("--schedule", required=True, help="Path to the schedule JSON file")
    ap.add_argument("--overrides", required=True, help="Path to the overrides JSON file")
    ap.add_argument("--from", dest="from_", required=True, help="window start (ISO8601 UTC)")
    ap.add_argument("--until", required=True, help="window end (ISO8601 UTC)")
    args = ap.parse_args()

    sched = json.load(open(args.schedule, "r", encoding="utf-8"))
    users = sched["users"]
    start = parse_iso8601_utc(sched["handover_start_at"])
    interval = int(sched["handover_interval_days"])
    
    #temp
    win_until = parse_iso8601_utc(args.until)

    base = generate_base_schedule(users, start, interval, win_until)

    print(json.dumps([
        {"user": e.user,
         "start_at": fmt_iso8601_z(e.start),
         "end_at": fmt_iso8601_z(e.end)} for e in base
         ], indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
