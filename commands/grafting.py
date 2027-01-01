"""A middle-growth seed can take a whole habitat into the bubble."""

from engine import display, grafting, parser


class GraftingMixin:
    def cmd_graft(self, args):
        if self.state["current_phase"] != "steward" or self.in_combat or self.in_recruit or self.in_social_encounter or self.in_compel:
            display.info("The steward can join land while safe at home.")
            return
        anchor = self.current_room()
        known = [(key, data) for key, data in self.state["zones"].items()
                 if data.get("graft") and self.rooms.get(data["entry_room"]) and self.rooms[data["entry_room"]].discovered]
        if not args:
            for key, data in known:
                if key in self.state.get("grafted_zones", {}):
                    display.info(data["name"] + " is joined to home.")
                else:
                    message = grafting.reason(self, key, anchor)
                    display.info(f"{data['name']}: {data['graft']['cost']} motes. " + (message or "Ready to join."))
            if not known:
                display.info("Find a lost piece of wild land first.")
            return
        # An explicit cost is the player's consent; preview otherwise.
        quoted_cost = int(args[-1]) if len(args[-1]) <= 6 and args[-1].isascii() and args[-1].isdigit() else None
        words = args[:-1] if quoted_cost is not None else args
        direction = parser.DIRECTION_ALIASES.get(words[-1]) if words else None
        if direction not in grafting.DIRECTIONS:
            direction = None
        query = " ".join(words[:-1] if direction else words).lower()
        fits = [(k, v) for k, v in known if query in (k, v["name"].lower(), v["name"].lower().removeprefix("the "))]
        if len(fits) != 1:
            display.info("Name a land you have found. Type GRAFT to see the known lands.")
            return
        key, zone = fits[0]
        block = grafting.reason(self, key, anchor)
        if block:
            display.info(block)
            return
        cost = zone["graft"]["cost"]
        if direction is None or quoted_cost is None:
            sites = [d for d in grafting.DIRECTIONS if grafting.link_plan(self, key, anchor, d)]
            display.info(f"Join {zone['name']} for {cost} motes. Open paths: {', '.join(sites) or 'none'}.")
            display.info(f"GRAFT {zone['name'].upper()} <direction> {cost}")
            return
        error = grafting.attach(self, key, anchor, direction, quoted_cost)
        if error:
            display.info(error)
            return
        self._log_event("zone_grafted", comic_weight=5, zone=key, anchor=anchor.id, motes_spent=cost)
        display.success(f"Roots draw {zone['name']} close. The bubble grows. {cost} motes spent.")
        if zone["graft"].get("needs_pond"):
            display.narrate("The pond bank meets the new shore. Wild water shines beyond it.")
        display.narrate(f"A path leads {direction}. Both of you can walk there for free.")
