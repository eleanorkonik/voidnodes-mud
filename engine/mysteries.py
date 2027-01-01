"""Small zone stories. Commands are matched as text, never evaluated."""

from engine import display


def validate(zone, rooms):
    story = zone.get("mystery")
    if not story:
        return
    if not story["steps"] or not story["title"]:
        raise ValueError("Missing mystery in " + zone["id"])
    for step in story["steps"]:
        if (step["room"] not in rooms or not step["answers"] or not step["prompt"]
                or set(step["answers"]).intersection(step.get("misses", []))):
            raise ValueError("Bad mystery step in " + zone["id"])


def stage(zone, quests):
    story = zone.get("mystery")
    if story:
        index = quests.get("zone:" + zone["id"], {}).get("step", 0)
        if index < len(story["steps"]):
            return story["steps"][index]
    return None


def describe(room, context):
    zone = context.get("zones", {}).get(room.zone, {})
    story = zone.get("mystery")
    if not story:
        return
    step = stage(zone, context.get("quests", {}))
    if step and step["room"] == room.id:
        display.narrate(step["prompt"])
    elif not step and room.id == story["steps"][-1]["room"]:
        display.narrate(story["after"])


def journal(game):
    """Show only stories in zones already reached."""
    shown = False
    for zone in game.state["zones"].values():
        if not zone.get("mystery"):
            continue
        entry = game.rooms.get(zone["entry_room"])
        if not entry or not entry.discovered:
            continue
        story = zone["mystery"]
        step = stage(zone, game.state.get("quests", {}))
        status = "active" if step else "complete"
        display.header(f"{story['title']} — {zone['name']} [{status}]")
        display.narrate(step["question"] if step else story["after"])
        shown = True
    return shown


def interact(game, cmd, args):
    """Accept USE, natural phrases and short answers only at the right fixture."""
    if cmd not in ("unknown", "look", "use", "say", "hint") or game.in_combat:
        return False
    room = game.current_room()
    if not room or room.zone == "skerry":
        return False
    zone = game.state["zones"].get(room.zone, {})
    step = stage(zone, game.state.get("quests", {}))
    if not step or step["room"] != room.id:
        return False
    if cmd == "hint":
        display.narrate(step["hint"])
        return True
    words = " ".join(args).lower().strip(" .!?").split()
    target = " ".join(w for w in words if w not in ("the", "a", "an"))
    if cmd == "look":
        detail = step.get("details", {}).get(target)
        if detail:
            display.narrate(detail)
        return bool(detail)
    if target in step.get("misses", []):
        display.narrate(step["miss_text"])
        return True
    if target not in step["answers"]:
        return False
    progress = game.state.setdefault("quests", {}).setdefault("zone:" + room.zone, {})
    progress["step"] = progress.get("step", 0) + 1
    progress["status"] = "active" if stage(zone, game.state["quests"]) else "complete"
    display.narrate(step["success"])
    return True
