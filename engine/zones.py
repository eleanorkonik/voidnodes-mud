"""Self-contained zone files. Never run code from a zone definition."""

import json


def validate(zone, items):
    """Validate links before a new zone can touch a world."""
    key = zone["id"]
    rooms = {r["id"]: r for r in zone["rooms"]}
    from engine import mysteries
    mysteries.validate(zone, rooms)
    from engine import grafting
    if zone["entry_room"] in rooms:
        grafting.validate_graft(zone, rooms)
    art = zone["artifact"]
    enemies = {e["id"] for e in zone.get("enemies_data", [])}
    if len(enemies) != len(zone.get("enemies_data", [])):
        raise ValueError(f"{key}: duplicate enemy")
    if zone["entry_room"] not in rooms or art["location"]["id"] not in rooms:
        raise ValueError(f"{key}: missing entry or artifact room")
    supplies = art.get("keep_items", [])
    bonus = art.get("daily_bonus")
    if (not isinstance(supplies, list) or bool(supplies) == (bonus is not None)
            or any(item not in items for item in supplies)):
        raise ValueError(f"{key}: choose one KEEP reward")
    if bonus is not None and (not isinstance(bonus, dict)
                              or bonus.get("action") not in ("craft", "upgrade", "fish", "heal")
                              or not isinstance(bonus.get("text"), str) or not bonus["text"].strip()):
        raise ValueError(f"{key}: invalid daily bonus")
    for rid, room in rooms.items():
        resources = room.get("resources", {})
        if "fish_water" in resources and resources["fish_water"] != "wild":
            raise ValueError(f"{rid}: zone fish water must be wild")
        if not set(room.get("enemies", [])) <= enemies:
            raise ValueError(f"{rid}: unknown enemy")
        if not set(room["exits"].values()) <= rooms.keys() | {"skerry_landing"}:
            raise ValueError(f"{rid}: exit outside zone")
        for direction, lock in room.get("locked_exits", {}).items():
            event, _, source = lock["condition"].partition(":")
            if event == "solved":
                valid = source == key and zone.get("mystery")
            elif event == "carry":
                valid = source in items and source in zone.get("scavenge_pool", [])
            else:
                valid = event in ("visited", "cleared") and source in rooms
            if (direction in room["exits"] or lock["target"] not in rooms or not valid
                    or not lock.get("locked_desc")):
                raise ValueError(f"{rid}: invalid gate")
    # A gate cannot be its own prerequisite. Assume reachable fights can be won.
    reached = {zone["entry_room"]}
    while True:
        before = len(reached)
        for rid in tuple(reached):
            room = rooms[rid]
            reached.update(dest for dest in room["exits"].values() if dest in rooms)
            for lock in room.get("locked_exits", {}).values():
                event, _, source = lock["condition"].partition(":")
                if event == "solved":
                    ready = all(step["room"] in reached for step in zone["mystery"]["steps"])
                elif event == "carry":
                    ready = any(source in rooms[r].get("items", []) for r in reached)
                else:
                    ready = source in reached
                if ready:
                    reached.add(lock["target"])
        if len(reached) == before:
            break
    if reached != rooms.keys():
        raise ValueError(f"{key}: unreachable rooms {sorted(rooms.keys() - reached)}")
    return enemies


def install(state, directory):
    """Install new self-contained zones once. Saved rooms and finds win on reload."""
    zones = state["zones"]
    enemy_ids = {e["id"] for z in zones.values() for e in z.get("enemies_data", [])}
    occupied = {r["id"] for z in [state["skerry"], *zones.values()] for r in z["rooms"]}
    for path in sorted(directory.glob("*.json")):
        if path.stem in zones:
            # Graft eligibility is new static metadata, not a reset of an old land.
            # Keep a custom/changed saved layout if it cannot safely accept it.
            saved = zones[path.stem]
            if "graft" not in saved:
                incoming = json.loads(path.read_text(encoding="utf-8"))
                if incoming.get("id") == path.stem and incoming.get("graft"):
                    from engine import grafting
                    candidate = dict(saved, graft=incoming["graft"])
                    try:
                        grafting.validate_graft(candidate, {r["id"]: r for r in saved["rooms"]})
                    except (KeyError, ValueError, TypeError):
                        pass
                    else:
                        saved["graft"] = incoming["graft"]
            continue
        zone = json.loads(path.read_text(encoding="utf-8"))
        key = zone["id"]
        local_ids = validate(zone, state["items_db"])
        if enemy_ids.intersection(local_ids):
            raise ValueError(f"{key}: enemy ID already in use")
        enemy_ids.update(local_ids)
        art = zone.pop("artifact")
        rooms = {r["id"]: r for r in zone["rooms"]}
        if (key != path.stem or len(rooms) != len(zone["rooms"]) or occupied.intersection(rooms)
                or art["id"] in state["artifacts"] or art["id"] in state["items_db"]):
            raise ValueError(f"Check zone and item IDs in {path.name}")
        zone["artifact_pool"] = [art["id"]]
        art["originZone"] = key
        for room in rooms.values():
            room["zone"] = key
            for field in ("npcs", "enemies", "items", "aspects"):
                room.setdefault(field, [])
        zones[key] = zone
        occupied.update(rooms)
        state["rooms"].update(rooms)
        state["artifacts"][art["id"]] = art
        state["zone_artifacts"][key] = art["id"]


def use_bonus(state, action):
    """Share daily charges across players. Keep the old feather save marker."""
    day = state["day"]
    kept = state["artifacts_status"]
    if (action == "craft" and kept.get("wax_feather") == "kept"
            and state.get("feather_used_day") != day):
        state["feather_used_day"] = day
        return "A drop of wax falls. The heat is just right!"
    for key, status in kept.items():
        if status != "kept":
            continue
        bonus = state["artifacts"].get(key, {}).get("daily_bonus")
        if bonus and bonus["action"] == action:
            used = state.setdefault("bonus_used_day", {})
            if used.get(key) != day:
                used[key] = day
                return bonus["text"]
