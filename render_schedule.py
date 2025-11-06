#!/usr/bin/env python3
import argparse, json, sys
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta



## Helper functions
def die(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(2)

def warn(msg):
    print(f"WARNING: {msg}", file=sys.stderr)

def load_json(path, name):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        die(f"Failed to load {name} JSON from '{path}': {e}")

def parse_iso8601_utc(s):
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = dt.astimezone(timezone.utc)
        return dt
    except Exception as e:
        die(f"Failed to parse ISO8601 UTC datetime '{s}': {e}")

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
        return die("No users in schedule")
    if interval_days <= 0:
        die("Handover interval days must be positive")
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

#overrides
def overlaps(a0, a1, b0, b1):
    return a0 < b1 and b0 < a1

def apply_single_override(entries, o_user, o_start, o_end):
    out = []
    for e in entries:
        if not overlaps(e.start, e.end, o_start, o_end):
            out.append(e)
            continue
        pre_s, pre_e = e.start, max(e.start, o_start)
        if pre_s < pre_e:
            out.append(Entry(
                user=e.user,
                start=pre_s,
                end=pre_e,
            ))
        mid_s, mid_e = max(e.start, o_start), min(e.end, o_end)
        if mid_s < mid_e:
            out.append(Entry(
                user=o_user,
                start=mid_s,
                end=mid_e,
            ))
        post_s, post_e = min(e.end, o_end), e.end
        if post_s < post_e:
            out.append(Entry(
                user=e.user,
                start=post_s,
                end=post_e,
            ))
    return out

def merge_adjacent(entries):
    if not entries:
        return []
    entries.sort(key = lambda x: (x.start, x.end))
    merged = [entries[0]]
    for e in entries[1:]:
        last = merged[-1]
        if last.user == e.user and last.end == e.start:
            merged[-1] = Entry(
                user=last.user,
                start=last.start,
                end=e.end,
            )
        else:
            merged.append(e)
    return merged


def apply_overrides(entries, overrides):
    if not isinstance(overrides, list):
        die("Overrides must contain a valid JSON array")
    for ov in overrides:
        for k in ("user", "start_at", "end_at"):
            if k not in ov:
                die(f"Override is missing required key: {k}")
        o_user = ov["user"]
        if not isinstance(o_user, str) or not o_user.strip():
            die("Override 'user' must be a non-empty string")
        o_start = parse_iso8601_utc(ov["start_at"])
        o_end = parse_iso8601_utc(ov["end_at"])
        if o_start >= o_end:
            warn(f"Ignoring invalid override with start_at >= end_at: user={o_user}, start_at={ov['start_at']}, end_at={ov['end_at']}")
            continue #ignore invalid override
        entries = apply_single_override(entries, o_user, o_start, o_end)
        entries = merge_adjacent(entries)
    return entries




#### MAIN ####
def main():
    ap = argparse.ArgumentParser(description="Render on call Incident Schedule")
    ap.add_argument("--schedule", required=True, help="Path to the schedule JSON file")
    ap.add_argument("--overrides", required=True, help="Path to the overrides JSON file")
    ap.add_argument("--from", dest="from_", required=True, help="window start (ISO8601 UTC)")
    ap.add_argument("--until", required=True, help="window end (ISO8601 UTC)")
    ap.add_argument("--compact", action="store_true", help="Output compact JSON")
    args = ap.parse_args()

    #load and validate schedule
    sched = load_json(args.schedule, "schedule")
    for k in ("users", "handover_start_at", "handover_interval_days"):
        if k not in sched:
            die(f"Schedule is missing required key: {k}")

    users = sched["users"]
    if not isinstance(users, list) or not users:
        die("Schedule 'users' must be a non-empty array ")
    start = parse_iso8601_utc(sched["handover_start_at"])
    interval = int(sched["handover_interval_days"])
    
    #parse window
    win_from = parse_iso8601_utc(args.from_)
    win_until = parse_iso8601_utc(args.until)
    if win_from >= win_until:
        die("Window start must be before window end")

    #load overrides
    overrides = load_json(args.overrides, "overrides")

    #build then check overrides then clip and finally merge
    base = generate_base_schedule(users, start, interval, win_until)
    with_overrides = apply_overrides(base, overrides)
    final = clip_to_window(with_overrides, win_from, win_until)
    final = merge_adjacent(final)

    payload = [
        {"user": e.user,
         "start_at": fmt_iso8601_z(e.start),
         "end_at": fmt_iso8601_z(e.end)} for e in final
    ]
    if args.compact:
        print(json.dumps(payload, separators=(",", ":")))
    else:
        print(json.dumps(payload, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
