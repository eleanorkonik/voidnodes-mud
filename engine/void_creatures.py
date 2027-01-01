"""Beacon visitors. Keys persist in saves. Only the loss line needs {room}."""
import random
from typing import NamedTuple


class Visitor(NamedTuple):
    sign: str
    threat: str
    loss: str
    miss: str
    scar: str


BANK = {
    "eels": Visitor(
        "Pale fins circle the rim.", "Glass teeth grip the rim.",
        "Void eels bite off {room}. The last bit goes dark.",
        "The eels snap at the rock. It holds.", "teeth marks"),
    "dust": Visitor(
        "Dust motes drift up. Each speck has legs.", "The dust hums. The rock turns soft.",
        "The motes lift {room} away, one grain at a time.",
        "A puff of dust sneezes and blows away.", "a line of tiny tracks"),
    "sleeper": Visitor(
        "A star blinks. So do the rest.", "Long arms curl up from below. Each cup has an eye.",
        "The eyes shut. A vast beak pulls {room} into its dream.",
        "The arms go limp. Something deep below starts to snore.", "rings as wide as wells"),
    "moth": Visitor(
        "A white moth lands on your shadow.", "Its wings spread past the rim. Pinholes let the stars through.",
        "The moth eats a hole in the dark. {room} falls through.",
        "The moth folds up small and slips into a crack.", "a fringe of white silk"),
    "choir": Visitor(
        "A small voice sings your last word back.", "A hundred throats sing it. The stone sings too.",
        "The choir hits one high note. {room} bursts like glass.",
        "One voice goes flat. The rest fall still.", "a low hum"),
    "snail": Visitor(
        "A wet trail winds across the sky.", "A black snail licks the rim flat. Its shell is full of doors.",
        "One door swings wide. {room} slides in. Click.",
        "The snail pulls in its horns. All the doors slam shut.", "a slick black curl"),
    "seam": Visitor(
        "A gold thread sticks out of the rock.", "Six thin hands tug on it. A seam starts to split.",
        "The hands pull. {room} comes loose like a patch of cloth.",
        "The thread snaps. The hands dart back.", "a row of empty stitch holes"),
    "calf": Visitor(
        "A lost calf calls. Its cry shakes your ribs.", "A mouth as wide as the sky comes up for air.",
        "The calf gulps down {room}. Far off, its mother calls back.",
        "A deep call draws the calf away.", "a pool of warm salt water"),
    "ink": Visitor(
        "An ink crab dips a claw in the dark.", "It draws a line round the edge of the world.",
        "The crab blots out {room}. Ink drips into the void.",
        "The crab runs dry. Its last line fades.", "a black thumbprint"),
    "hare": Visitor(
        "A pair of long ears pokes up through the ground.", "The ground drums. A pale hare kicks from below.",
        "The hare digs straight up. {room} caves in behind it.",
        "The hare hits hard stone. The thumps fade.", "two deep claw marks"),
    "mirror": Visitor(
        "A silver fish swims by. You see your face in its side.",
        "Your face turns to watch the rim. You did not turn.",
        "The fish rolls over. {room} swims off in its scales.",
        "The fish darts off. Your face is yours again.", "a pool that shows no sky"),
    "nest": Visitor(
        "A nest of dark twigs drifts past.", "A chick pecks at the sky from the other side.",
        "The sky cracks. {room} drops into a wide red throat.",
        "The chick tires. The cracks seal up.", "a chip of blue shell"),
}


def draw(state, zone):
    """Spend one card when work starts, even if several beacons are active."""
    deck = state.setdefault("void_deck", [])
    deck[:] = [key for key in deck if key in BANK]
    if not deck:
        deck.extend(BANK)
        random.shuffle(deck)
    last = state.get("last_visitor")
    local = zone.get("last_visitor")
    choices = [key for key in deck if key != last and key != local]
    key = (choices or [k for k in deck if k != last] or deck)[-1]
    deck.remove(key)
    state["last_visitor"] = zone["last_visitor"] = key
    zone["visitor"] = key


def visitor(zone):
    # A save made during the original warnings already has eels.
    return BANK.get(zone.get("visitor"), BANK["eels"])


def node_key(state, zone_id):
    """Return the stable four-zone node that owns a zone."""
    mapping = state.setdefault("void_node_for_zone", {})
    if zone_id in mapping:
        return mapping[zone_id]
    sky = state.get("sky", {})
    groups = sky.get("node_groups", [])
    for index, group in enumerate(groups, 1):
        if zone_id in group:
            key = f"node-{index}"
            mapping.update({zone: key for zone in group})
            return key
    ordered = list(dict.fromkeys(
        sky.get("passed", []) + sky.get("near", []) + sky.get("deck", [])
    ))
    if zone_id not in ordered:
        ordered.append(zone_id)
    index = ordered.index(zone_id) // 4 + 1
    key = f"node-{index}"
    mapping.update({
        zone: key for zone in ordered[(index - 1) * 4:index * 4]
    })
    return key


def creature_for(state, zone):
    """Assign one visitor to a node and share it across that node's zones."""
    if zone.get("eel_noise") and zone.get("visitor") == "eels":
        return BANK["eels"]
    key = node_key(state, zone["id"])
    assignments = state.setdefault("void_node_visitors", {})
    visitor_key = assignments.get(key)
    if visitor_key not in BANK:
        legacy = zone.get("visitor")
        legacy_deck = state.get("void_deck", [])
        if zone.get("eel_noise") and not zone.get("visitor") and key not in assignments:
            visitor_key = "eels"
        elif legacy_deck and key not in assignments:
            visitor_key = next((item for item in reversed(legacy_deck) if item in BANK), "eels")
            if visitor_key in legacy_deck:
                legacy_deck.remove(visitor_key)
        elif legacy in BANK and key not in assignments:
            visitor_key = legacy
        else:
            deck = state.setdefault("void_node_deck", [])
            deck[:] = [item for item in deck if item in BANK]
            if not deck:
                deck.extend(BANK)
                random.Random().shuffle(deck)
            visitor_key = deck.pop()
        assignments[key] = visitor_key
    zone["visitor"] = visitor_key
    return BANK[visitor_key]
