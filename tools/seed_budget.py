"""Estimate lifetime seed growth from one find per zone, using bundled data."""

import argparse
import json
from pathlib import Path


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def artifact_values(data, extra_zones=None):
    artifacts = read_json(data / "artifacts.json")
    zones = {}
    for path in sorted((data / "zones").glob("*.json")):
        zone = read_json(path)
        pool = zone.get("artifact_pool", [])
        if pool:
            zones[zone["id"]] = [artifacts[item]["mote_value"] for item in pool]

    added_paths = sorted((data / "zones" / "added").glob("*.json"))
    if extra_zones:
        added_paths.extend(sorted(extra_zones.glob("*.json")))
    for path in added_paths:
        zone = read_json(path)
        zone_id = zone["id"]
        if zone_id in zones:
            raise ValueError(f"Repeated zone in budget: {zone_id}")
        zones[zone_id] = [zone["artifact"]["mote_value"]]
    return zones


def lifetime_bounds(start, zones, keeps):
    # Lowest spawns plus most expensive keeps. Highest spawns plus cheapest keeps.
    low = sorted(min(values) for values in zones.values())
    high = sorted(max(values) for values in zones.values())
    return start + sum(low[:len(low) - keeps]), start + sum(high[keeps:])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--extra-zones", type=Path, help="Directory of additional zone JSON files")
    parser.add_argument("--keep", type=int, nargs="+", default=[0, 6, 10])
    args = parser.parse_args()
    if args.extra_zones and not any(args.extra_zones.glob("*.json")):
        parser.error("--extra-zones must contain zone JSON files")

    seed = read_json(args.data / "world_seed.json")
    zones = artifact_values(args.data, args.extra_zones)
    target = seed["stage_thresholds"][-1]
    start = seed["total_motes_fed"]
    print(f"{len(zones)} zone finds. Start at {start}. Maturity takes {target} lifetime motes.")
    print("All eligible finds recovered. Travel, graft costs and other growth sources excluded.")
    for keeps in args.keep:
        if not 0 <= keeps <= len(zones):
            parser.error(f"--keep must be between 0 and {len(zones)}")
        low, high = lifetime_bounds(start, zones, keeps)
        print(f"Keep {keeps:2}  Lifetime {low:3} to {high:3}  Shortfall at low end {max(0, target - low)}")


if __name__ == "__main__":
    main()
