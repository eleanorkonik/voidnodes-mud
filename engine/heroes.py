"""Shared adventurers. Names are labels, never role or save-slot keys."""
from engine import display

HAIR = ("braids", "curls", "crop", "bald", "waves")
EYES = ("brown", "blue", "grey", "green", "gold")
ROLES = ("steward", "explorer")


DEFAULTS = {
    "steward": "Dark curls. A nose full of freckles. One curl sticks straight up.",
    "explorer": "A thin scar runs up one cheek. One ear has a nick in it.",
}


def portrait(game, role):
    custom = game.state.get("portraits", {}).get(role)
    if custom:
        return custom
    look = game.state.get("looks", {}).get(role)
    if look:
        hair, eyes = look
        cut = {"crop": "short hair", "bald": "a shaved head"}.get(hair, hair)
        return f"{getattr(game, role).name} has {cut} and {eyes} eyes."
    return DEFAULTS[role]


def describe(game, role):
    display.narrate(portrait(game, role))


def first_sight(game):
    display.narrate("A scrap of tin shines at your feet. A face looks back.")
    display.seed_speak("You can see through my eyes. I can see through yours, too!")
    display.seed_speak(f"That's you in the tin. {game.steward_name}, the steward.")
    display.seed_speak(portrait(game, "steward"))
    display.seed_speak("Is that right?")
    display.prose("HINT for names and looks. COMMANDS for a list of words you can use.")
    game.state["portrait_question"] = True


def how_to_change():
    display.prose("Pick a name with STEWARD Fern or EXPLORER Kit.")
    display.prose("For your look, use your own words. Try DESCRIBE SELF I have red hair.")


def describe_self(game, args):
    role = "explorer" if game.state["current_phase"] == "explorer" else "steward"
    if not args:
        describe(game, role)
        display.prose("Write one line, like this: DESCRIBE SELF I have a long red braid.")
        return
    text = args[0]
    if not text.isprintable() or len(text) > 200 or any(len(w) > 40 for w in text.split()):
        display.info("Use one short line. Keep it to 200 letters or less.")
        return
    game.state.setdefault("portraits", {})[role] = text
    game.state.pop("portrait_question", None)
    display.seed_speak("Oh! Now I see you.")
    describe(game, role)


def customize(game, role, args):
    if not args:
        display.prose(f"{role.title()} · {getattr(game, role).name}")
        describe(game, role)
        display.prose(f"Type {role.upper()} and a name. You can add hair and eyes.")
        display.prose("Hair: " + ", ".join(HAIR))
        display.prose("Eyes: " + ", ".join(EYES))
        return
    if len(args) not in (1, 3):
        display.info(f"Use {role.upper()} to see the choices.")
        return
    name = args[0]
    other = "explorer" if role == "steward" else "steward"
    taken = {"seed", "tuft", "self", "me", "myself", "to", "focus", "a", "an", "the",
             "at", *ROLES, game.seed_name.lower(), getattr(game, other).name.lower()}
    for key, npc in game.npcs_db.items():
        if key != "sevarik":
            taken.update((key, npc["name"].lower()))
    if not name.isalpha() or not 1 <= len(name) <= 16 or name in taken:
        display.info("Pick a free name. Use 1 to 16 letters.")
        return
    if len(args) == 3:
        if args[1] not in HAIR or args[2] not in EYES:
            display.info(f"Use {role.upper()} to see hair and eye choices.")
            return
        game.state.setdefault("looks", {})[role] = args[1:]
        game.state.get("portraits", {}).pop(role, None)
    hero = getattr(game, role)
    old = hero.name
    hero.name = game.state[role + "_name"] = name.capitalize()
    game.state[role]["name"] = hero.name
    if role == "explorer" and "sevarik" in game.npcs_db:
        game.npcs_db["sevarik"]["name"] = hero.name
    if game.agents_db.get(old.lower(), {}).get("role") == role:
        agent = game.agents_db.pop(old.lower())
        agent["name"] = hero.name
        speech = agent.get("dialogue", {})
        if "greeting" in speech:
            speech["greeting"] = speech["greeting"].replace(old, hero.name, 1)
        game.agents_db[hero.name.lower()] = agent
    display.prose(f"{hero.name} is the {role}.")
    describe(game, role)
