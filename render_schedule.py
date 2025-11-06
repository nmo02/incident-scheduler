import argparse, json, sys

def main():
    ap = argparse.ArgumentParser(description="Render on call Incident Schedule")
    ap.add_argument("--schedule", required=True, help="Path to the schedule JSON file")
    ap.add_argument("--overrides", required=True, help="Path to the overrides JSON file")
    ap.add_argument("--from", dest"=from_", required=True, help="window start (ISO8601 UTC)")
    ap.add_argument("--until", required=True, help="window end (ISO8601 UTC)")
    args = ap.parse_args()

    print(json.dumps({
        "schedule": args.schedule,
        "overrides": args.overrides,
        "from": args.from_,
        "until": args.until,
        }, indent=2))
    return 0

if __name__ == "__main__":
    sys.exit(main())
    