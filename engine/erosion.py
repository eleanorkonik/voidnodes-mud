"""Noise at a beacon draws void creatures. Only the live, open graph can shrink."""
from collections import deque

from engine import display, masterwork, void_creatures


def _paths(edges, start, skip=None):
    paths = {start: None}
    queue = deque([start])
    while queue:
        here = queue.popleft()
        for there in edges[here]:
            if there != skip and there not in paths:
                paths[there] = here
                queue.append(there)
    return paths


def _edge(game, zone):
    """Prefer the farthest edge. Keep both outward and homeward paths."""
    entry = zone["entry_room"]
    rooms = {r["id"]: game.rooms[r["id"]] for r in zone["rooms"]}
    protected = {entry, game.state.get("explorer_location"), game.state.get("steward_location")}
    for people in (game.agents_db, game.npcs_db):
        protected.update(person.get("location") for person in people.values())
    quest = game.state.get("quests", {}).get("zone:" + zone["id"], {})
    steps = zone.get("mystery", {}).get("steps", [])
    if quest.get("status") != "complete":
        protected.update(step["room"] for step in steps[quest.get("step", 0):])

    edges = {}
    back = {rid: [] for rid in rooms}
    for rid, room in rooms.items():
        if (room.npcs or room.assigned_npcs or room.locked_exits or room.structures
                or any(game.items_db.get(masterwork.base_id(x), {}).get("type") == "fixture"
                       for x in room.items)):
            protected.add(rid)
        protected.update(lock.get("target") for lock in room.locked_exits.values())
        edges[rid] = [other for other in room.exits.values() if other in rooms]
        for other in edges[rid]:
            back[other].append(rid)

    out = _paths(edges, entry)
    home = _paths(back, entry)
    for rid in reversed(out):
        if rid in protected or rid not in home:
            continue
        if (out.keys() - {rid} == _paths(edges, entry, rid).keys()
                and home.keys() - {rid} == _paths(back, entry, rid).keys()):
            return rooms[rid], rooms[out[rid]]
    return None


def warning(zone, state=None):
    if state is not None:
        void_creatures.creature_for(state, zone)
    noise = zone.get("eel_noise", 0)
    if not noise:
        return "Work here draws things from the void. They eat the land."
    beast = void_creatures.visitor(zone)
    if noise == 1:
        return beast.sign + " Two more jobs may cost us land."
    return beast.threat + " One more job could cost us ground."


def work(game, room):
    key = room.zone
    state = game.state
    if (key == "skerry" or key not in state.get("beacons", {})
            or key in state.get("grafted_zones", {}) or not game._is_zone_depleted(key)):
        return
    zone = state["zones"][key]
    node = void_creatures.node_key(state, key)
    beast = void_creatures.creature_for(state, zone)
    game._stop_for_eels = True
    if zone.get("eel_noise", 0) < 2:
        zone["eel_noise"] = zone.get("eel_noise", 0) + 1
        display.narrate(warning(zone, state))
        return
    zone["eel_noise"] = 0
    mark = zone.get("visitor", "eels")
    pair = _edge(game, zone)
    if not pair:
        display.narrate(beast.miss)
        state.setdefault("void_node_visitors", {}).pop(node, None)
        zone.pop("visitor", None)
        return
    lost, shore = pair
    state.setdefault("void_node_visitors", {}).pop(node, None)
    zone.pop("visitor", None)
    zone.setdefault("eaten", []).append(lost.id)
    for row in zone["rooms"]:
        other = game.rooms[row["id"]]
        for direction, target in list(other.exits.items()):
            if target == lost.id:
                del other.exits[direction]
                other.resources.setdefault("lost_paths", []).append(direction)
                other.resources.setdefault("void_scars", {})[direction] = mark
    lost.exits.clear()
    lost.discovered = False
    display.narrate(beast.loss.format(room=lost.name))
    if lost.items:
        shore.items.extend(lost.items)
        lost.items.clear()
        display.narrate(f"Loose things wash up at {shore.name}.")
