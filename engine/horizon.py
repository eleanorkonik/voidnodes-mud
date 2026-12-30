"""The skerry moves only by choice. Save zone IDs, never a pack index."""
import random

from engine import display


def shuffle(keys):
    random.shuffle(keys)


def register_node(state, group):
    """Record a four-zone sky group without changing its order."""
    group = list(dict.fromkeys(group))
    if not group:
        return None
    sky = state.setdefault("sky", {"near": [], "passed": [], "deck": []})
    groups = sky.setdefault("node_groups", [])
    for index, known_group in enumerate(groups, 1):
        if set(known_group) == set(group):
            mapping = state.setdefault("void_node_for_zone", {})
            mapping.update({zone: f"node-{index}" for zone in known_group})
            return f"node-{index}"
    index = len(groups) + 1
    groups.append(group)
    mapping = state.setdefault("void_node_for_zone", {})
    mapping.update({zone: f"node-{index}" for zone in group})
    return f"node-{index}"


def prepare(state):
    """Freeze one draw per world. Later packs join the tail of the deck."""
    sky = state.setdefault("sky", {"near": [], "passed": [], "deck": []})
    dealt = set(sky["near"] + sky["passed"] + sky["deck"])
    fresh = [k for k in state["zones"] if k not in dealt]
    if fresh:
        shuffle(fresh)
        sky["deck"].extend(fresh)
    if not sky["near"] and not sky["passed"]:
        sky["near"], sky["deck"] = sky["deck"][:4], sky["deck"][4:]
    if not sky.get("node_groups"):
        ordered = list(dict.fromkeys(sky.get("passed", []) + sky["near"] + sky["deck"]))
        for start in range(0, len(ordered), 4):
            register_node(state, ordered[start:start + 4])
    else:
        register_node(state, sky.get("near", []))


def known(game, key):
    entry = game.rooms.get(game.state["zones"][key]["entry_room"])
    return (key in game.state.get("beacons", {}) or key in game.state.get("cleared_zones", [])
            or bool(entry and entry.discovered))


def nearby(state):
    return state["sky"]["near"]


def ahead(game):
    state = game.state
    for key in state["sky"]["deck"]:
        zone = state["zones"].get(key)
        if (zone and key not in state.get("grafted_zones", {})
                and zone["entry_room"] in game.rooms and not known(game, key)):
            yield key


def advance(game, args, warning):
    from itertools import islice

    state = game.state
    if game.current_room().id != "skerry_landing" or state["current_phase"] != "explorer":
        display.info("Only the explorer at the pad can move the skerry.")
        return
    group = list(islice(ahead(game), 4))
    if not group:
        display.narrate("No new lights shine beyond this sky.")
        return
    here = [k for k in nearby(state) if k in state["zones"]]
    lost = [k for k in here if not known(game, k) and k not in state.get("grafted_zones", {})]
    plan = (here, lost, group)
    if args != ["yes"] or warning != plan:
        if lost:
            display.prose("You will lose these places for good:")
            for key in lost:
                display.prose("• " + state["zones"][key]["name"])
        display.prose("The whole skerry will move. You can still visit places you know.")
        display.prose("Type SEEK FARTHER YES to move. Do anything else to stay.")
        game._sky_warning = plan
        return
    old = state["sky"]
    rest = old["deck"][old["deck"].index(group[-1]) + 1:]
    state["sky"] = {
        "near": group,
        "passed": old["passed"] + here,
        "deck": rest,
        "node_groups": old.get("node_groups", []),
    }
    register_node(state, group)
    # A live host saves its candidate after the command.
    if not getattr(game, "_sky_seat", None) and not game.try_save(silent=True):
        state["sky"] = old
        display.info("The skerry stayed put.")
        return
    display.narrate("The skerry slides through the dark. New lights come into view.")
    game.cmd_look([])
