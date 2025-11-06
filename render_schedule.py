#!/usr/bin/env python3
import argparse, json, sys
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from typing import List


## Helper functions
def die(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(2)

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
    
    def clipped(self, win_start, win_end):
        s = max(self.start, win_start)
        e = min(self.end, win_end)
        if s >= e:
            return None
        return Entry(
            user=self.user,
            start=s,
            end=e,
        )

## base schedule
def generate_base_schedule(users, handover_start, interval_days, until):
    if not users:
        return []
    if interval_days <= 0:
        raise ValueError("handover_interval_days must be positive")
    out = []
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

def clip_to_window(entries, win_start, win_end):
    clipped = []
    for e in entries:
        ce = e.clipped(win_start, win_end)
        if ce is not None:
            clipped.append(ce)
    return clipped


#### MAIN ####
def main():
    ap = argparse.ArgumentParser(description="Render on call Incident Schedule")
    ap.add_argument("--schedule", required=True, help="Path to the schedule JSON file")
    ap.add_argument("--overrides", required=True, help="Path to the overrides JSON file")
    ap.add_argument("--from", dest="from_", required=True, help="window start (ISO8601 UTC)")
    ap.add_argument("--until", required=True, help="window end (ISO8601 UTC)")
    args = ap.parse_args()

    try:
        sched = json.load(open(args.schedule, "r", encoding="utf-8"))
    except Exception as e:
        die(f"Failed to load schedule file: {e}")
    for k in ("users", "handover_start_at", "handover_interval_days"):
        if k not in sched:
            die(f"Schedule file is missing required key: {k}")

    users = sched["users"]
    start = parse_iso8601_utc(sched["handover_start_at"])
    interval = int(sched["handover_interval_days"])
    
    #parse window
    win_from = parse_iso8601_utc(args.from_)
    win_until = parse_iso8601_utc(args.until)
    if win_from >= win_until:
        die("Window start must be before window end")

    #build then clip
    base = generate_base_schedule(users, start, interval, win_until)
    final = clip_to_window(base, win_from, win_until)

    print(json.dumps([
        {"user": e.user,
         "start_at": fmt_iso8601_z(e.start),
         "end_at": fmt_iso8601_z(e.end)} for e in final
         ], indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
