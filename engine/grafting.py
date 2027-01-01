"""Join a resolved habitat to the home bubble without cloning its rooms."""

from engine import fisheries

DIRECTIONS = {"north":"south", "south":"north", "east":"west", "west":"east",
              "northeast":"southwest", "southwest":"northeast", "northwest":"southeast", "southeast":"northwest"}
MIN_RESERVE = 2  # keep the seed alive and one mote for a later trip


def is_joined_crossing(state, from_id, to_id):
    pair = {from_id, to_id}
    return any(pair == {link["anchor"], link["entry"]} for link in state.get("grafted_zones", {}).values())


def validate_graft(zone, rooms):
    data = zone.get("graft")
    if data is None:
        return
    if (not isinstance(data, dict) or type(data.get("cost")) is not int or data["cost"] < 10
            or not isinstance(data.get("habitat"), str) or not data["habitat"].strip()
            or type(data.get("needs_pond", False)) is not bool):
        raise ValueError(f"{zone['id']}: invalid graft")
    entry = rooms[zone["entry_room"]]
    if list(entry["exits"].values()).count("skerry_landing") != 1:
        raise ValueError(f"{zone['id']}: graft needs one path home")
    if data.get("needs_pond") and not any(r.get("resources", {}).get("fish_water") == "wild" for r in rooms.values()):
        raise ValueError(f"{zone['id']}: pond graft needs wild water")


def reason(game, zone_id, anchor):
    """Check all conditions without spending or moving anything."""
    zone = game.state["zones"].get(zone_id, {})
    meta = zone.get("graft")
    if not meta:
        return "The seed cannot join that scrap yet."
    if zone_id in game.state.get("grafted_zones", {}):
        return "That land is already inside the bubble."
    entry = game.rooms.get(zone["entry_room"])
    if not entry or not entry.discovered or not game._is_zone_depleted(zone_id):
        return "Explore the land and finish its find first."
    if zone.get("mystery") and game.state.get("quests", {}).get("zone:" + zone_id, {}).get("status") != "complete":
        return "Solve the land's mystery first."
    if game.seed.growth_stage < 2:
        return "The seed needs to grow. Feed it to 75 motes in all."
    if zone_id in game.state.get("beacons", {}):
        return "Take your beacon back first."
    if anchor is None or anchor.zone != "skerry":
        return "Stand at home to join new land."
    if meta.get("needs_pond") and (anchor.id != "skerry_pond" or fisheries.population(anchor.resources, game.state["day"]) < fisheries.BREEDERS):
        return "Stand at a stocked fish pond. Leave two fish to breed."
    other = game.rooms.get(game.state.get("explorer_location"))
    if not other or (other.zone != "skerry" and other.zone not in game.state.get("grafted_zones", {})):
        return "Bring the explorer home first."
    if game.seed.motes < meta["cost"] + MIN_RESERVE:
        return f"Need {meta['cost']} motes to join the land, and {MIN_RESERVE} left to live and travel."
    return None


def link_plan(game, zone_id, anchor, direction):
    """Find an open shared direction and its reciprocal entry exit."""
    back = DIRECTIONS.get(direction)
    if not back or direction in anchor.exits or direction in anchor.locked_exits:
        return None
    entry = game.rooms[game.state["zones"][zone_id]["entry_room"]]
    old_home = [d for d, target in entry.exits.items() if target == "skerry_landing"]
    if len(old_home) != 1:
        return None
    if (back in entry.exits and back != old_home[0]) or back in entry.locked_exits:
        return None
    return entry, old_home[0], back


def attach(game, zone_id, anchor, direction, quoted_cost):
    """Commit one permanent join only after all guards pass."""
    error = reason(game, zone_id, anchor)
    if error:
        return error
    cost = game.state["zones"][zone_id]["graft"]["cost"]
    if quoted_cost != cost:
        return f"Joining costs {cost} motes. Include that number to agree."
    plan = link_plan(game, zone_id, anchor, direction)
    if plan is None:
        return "That path is blocked. Pick an open direction."
    entry, old_home, back = plan
    if not game.seed.spend_motes(cost):
        return "Not enough motes."
    del entry.exits[old_home]
    entry.exits[back] = anchor.id
    anchor.exits[direction] = entry.id
    # Game rooms and Skerry rooms may be separate live objects.
    game.skerry.get_room(anchor.id).exits[direction] = entry.id
    game.state.setdefault("grafted_zones", {})[zone_id] = {
        "anchor": anchor.id, "entry": entry.id, "direction": direction, "back": back, "cost": cost,
    }
    return None
