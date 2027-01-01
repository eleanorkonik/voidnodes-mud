"""Fish for food or a living pair. A managed pond grows at dawn."""

from engine import erosion, dice, display, fisheries, zones


class FishingMixin:
    def _water_room(self):
        room = self.current_room()
        if room is None or self.in_combat or self.in_recruit or self.in_social_encounter or self.in_compel:
            display.error("Finish what you are doing first.")
            return None
        if room.has_enemies():
            display.error("It is not safe to fish here yet.")
            return None
        return room

    def cmd_stock(self, args):
        """Release a live pair into the home pond, not into a wild habitat."""
        room = self._water_room()
        if room is None:
            return
        if room.id != "skerry_pond" or room.resources.get("fish_water") != "pond":
            display.error("Stand at your fish pond to stock it.")
            return
        if args and " ".join(args) not in ("pond", "fish pond", "fish", "pond with fish", "pond with live fish", "live fish", "live fish pair"):
            display.error("Use STOCK POND to let a live pair go.")
            return
        char = self.current_character()
        if "live_fish_pair" not in char.inventory:
            display.error("You need a live fish pair from wild water.")
            return
        day = self.state["day"]
        if not fisheries.add_stock(room.resources, day):
            display.info("The pond is full. Keep the pair for later.")
            return
        char.remove_from_inventory("live_fish_pair")
        display.success("Two fish slip into the pond. Leave two or more to breed.")
        self._log_event("pond_stocked", comic_weight=2, count=fisheries.population(room.resources, day))

    def cmd_fish(self, args):
        """FISH for food; FISH STOCK for a live pair in wild water."""
        room = self._water_room()
        if room is None:
            return
        target = " ".join(args)
        if target not in ("", "stock", "for stock", "for fish", "fish", "pond", "lake", "river"):
            display.error("Use FISH for food or FISH STOCK for a live pair.")
            return
        stock = target in ("stock", "for stock")
        day = self.state["day"]
        block = fisheries.can_cast(room.resources, day, stock=stock)
        if block:
            display.info(block)
            return
        item = "live_fish_pair" if stock else "fresh_fish"
        char = self.current_character()
        # No cost, roll or artifact charge if the cast cannot yield a safe catch.
        if not self._can_take_item(char, item, allow_overflow=False):
            display.info("Make room in your pack first.")
            return
        skill = char.get_skill("Notice") + self._consume_invoke_bonus(skill="Notice")
        help_text = zones.use_bonus(self.state, "fish")
        if help_text:
            skill += 1
            display.success(help_text + " +1 to your roll.")
        dc = 2 if stock or room.resources.get("fish_water") == "wild" else 1
        _, shifts, _ = dice.skill_check(skill, dc)
        fisheries.finish_cast(room.resources, day, shifts >= 0)
        erosion.work(self, room)
        if shifts < 0:
            display.narrate("A fish slips free. The water grows still.")
            return
        char.add_to_inventory(item)
        display.success("You net a live pair. Keep them for your pond." if stock else "A fish shines on the line. You pack it for a meal.")
        self._log_event("fish_caught", comic_weight=2, item_found=item, stock=stock)
