"""Artifacts domain — feed, keep, offer, artifact location tracking."""

from engine import display, aspects


class ArtifactsMixin:
    """Mixin providing artifact commands and helpers for the Game class."""

    def _on_artifact_resolved(self, art_id):
        """Called when any artifact is resolved. Increments zones_cleared for zone artifacts."""
        # Only zone artifacts count as zone clears
        zone_artifacts = self.state.get("zone_artifacts", {})
        for zone_id, chosen in zone_artifacts.items():
            if chosen != art_id:
                continue
            cleared = self.state.setdefault("cleared_zones", [])
            if zone_id in cleared:
                return
            cleared.append(zone_id)
            self.state["zones_cleared"] = self.state.get("zones_cleared", 0) + 1
            results = aspects.check_auto_heal(self)
            for char_key, original_sev, consequence_text, event_type in results:
                char_name = self.state.get(f"{char_key}_name", char_key.title())
                if event_type == "cleared":
                    display.success(f"  {char_name}'s {original_sev} injury ({consequence_text}) has fully healed.")
                else:
                    display.info(f"  {char_name}'s {original_sev} injury ({consequence_text}) is improving.")

            self._make_zone_safe(zone_id)
            return

    def _make_zone_safe(self, zone_id):
        """Keep the rooms and their contents for later beacon trips."""
        for data in self.state["zones"].get(zone_id, {}).get("rooms", []):
            room = self.rooms.get(data["id"])
            if room:
                room.enemies.clear()

    def cmd_feed(self, args):
        """FEED <item> — shorthand for GIVE <item> TO <seed>."""
        if not args:
            display.error(f"Feed what to {self.seed_name}?")
            return
        self.cmd_give(args + ["to", self.seed_name.lower()])

    def _choose_artifact(self, target, char):
        """An exact name wins; otherwise search the pack, not distant finds."""
        target = target.removeprefix("the ").strip()
        names = {key: art.get("name", "").lower() for key, art in self.artifacts_db.items()}
        exact = [key for key, name in names.items() if target in (name, key)]
        held = set(char.inventory)
        if not target:
            return None, None, False
        matches = ([key for key in exact if key in held] if exact else
                   [key for key, name in names.items() if key in held and (target in name or target == key)])
        if len(matches) > 1:
            options = ", ".join(self.artifacts_db[key]["name"] for key in matches)
            display.info(f"Which find? Use its full name: {options}.")
            return None, None, True
        if matches:
            key = matches[0]
            return key, self.artifacts_db[key], False
        if len(exact) == 1:
            key = exact[0]
            return key, self.artifacts_db[key], False
        # Preserve the already-kept message when no matching find is held.
        kept = [key for key, name in names.items()
                if target in name and self.state.get("artifacts_status", {}).get(key) == "kept"]
        if len(kept) == 1:
            key = kept[0]
            return key, self.artifacts_db[key], False
        return None, None, False

    def cmd_keep(self, args):
        if not args:
            display.error("Keep which artifact?")
            return

        target = " ".join(args).lower()
        room = self.current_room()

        # Skerry-only restriction for artifacts
        if room and room.zone != "skerry":
            display.error("You need to be back at the skerry to decide what to do with artifacts.")
            return

        char = self.current_character()
        art_id, art, ambiguous = self._choose_artifact(target, char)
        if ambiguous:
            return
        if art:
            if self.state.get("artifacts_status", {}).get(art_id) == "kept":
                display.info("You already chose to keep it.")
                return
            if art_id in char.inventory:
                self.state.setdefault("artifacts_status", {})[art_id] = "kept"
                self._on_artifact_resolved(art_id)

                if art_id in ("wax_feather", "eliok_house") or art.get("keep_items") or art.get("daily_bonus"):
                    for item in art.get("keep_items", []):
                        self.rooms["skerry_landing"].add_item(item)
                    # These finds stay at home for both roles.
                    char.remove_from_inventory(art_id)
                    self._move_artifact(art_id, None, None)
                display.success(f"You keep the {art['name']}.")
                self._log_event("artifact_kept", comic_weight=5,
                                artifact_id=art_id, artifact_name=art["name"],
                                bonuses=art.get("stat_bonuses", {}))
                if art.get("stat_bonuses"):
                    for skill, bonus in art["stat_bonuses"].items():
                        display.success(f"  +{bonus} {skill} while carried!")
                if art.get("keep_effect"):
                    display.narrate(self.sub(art["keep_effect"]))
                return

        display.narrate(f"No artifact called '{target}' to keep here.")

    def _house_waits(self):
        return (self.state.get("artifacts_status", {}).get("eliok_house") == "kept"
                and not any(room.eliok_house for room in self.skerry.get_all_rooms()))

    def _plant_house(self, site):
        if self.state["current_phase"] != "steward" or self.current_room().zone != "skerry":
            display.info("The steward can plant the house at home.")
            return
        if not self._house_waits():
            display.info("No small house waits for roots.")
            return
        if site not in ("garden", "shelter"):
            display.narrate(self.artifacts_db["eliok_house"]["keep_effect"])
            return
        room = self.skerry.get_room("skerry_" + site)
        if not room:
            display.info("There is no garden yet. The house can wait.")
            return

        # Older saves left a kept house in its owner's pack.
        for owner in (self.explorer, self.steward):
            owner.remove_from_inventory("eliok_house")
        self._move_artifact("eliok_house", None, None)
        room.eliok_house = self.rooms[room.id].eliok_house = True
        self._log_event("house_rooted", comic_weight=4, site=site)
        display.narrate("Roots grip the soil. The little house grows tall.")
        display.narrate(room.house_text())

    def _locate_artifact(self, art_id):
        """Resolve an artifact's location to (loc_type, zone, room_or_holder).

        Returns (None, None, None) if the artifact has no location (consumed).
        """
        art = self.artifacts_db.get(art_id)
        if not art:
            return None, None, None
        loc = art.get("location")
        if not loc:
            return None, None, None

        loc_type = loc.get("type")
        loc_id = loc.get("id")

        if loc_type == "room":
            room = self.rooms.get(loc_id)
            if room:
                return "room", room.zone, room
            return "room", None, None
        elif loc_type == "inventory":
            # loc_id is "explorer" or "steward"
            char_loc = self.state.get(f"{loc_id}_location")
            room = self.rooms.get(char_loc) if char_loc else None
            zone = room.zone if room else "skerry"
            return "inventory", zone, loc_id
        elif loc_type == "npc":
            npc = self.npcs_db.get(loc_id)
            npc_loc = npc.get("location") if npc else None
            room = self.rooms.get(npc_loc) if npc_loc else None
            zone = room.zone if room else None
            return "npc", zone, loc_id
        return None, None, None

    def _move_artifact(self, art_id, loc_type, loc_id):
        """Move an artifact to a new location. Single point of control for all artifact movement.

        loc_type: "room", "inventory", "npc", or None (consumed/removed)
        loc_id: room id, "explorer"/"steward", npc id, or None
        """
        art = self.artifacts_db.get(art_id)
        if not art:
            return
        if loc_type is None:
            art["location"] = None
        else:
            art["location"] = {"type": loc_type, "id": loc_id}

    def _artifacts_in_room(self, room_id):
        """Find all unresolved artifacts whose location is a specific room."""
        results = []
        for art_id, art in self.artifacts_db.items():
            loc = art.get("location")
            if not loc:
                continue
            if loc.get("type") == "room" and loc.get("id") == room_id:
                status = self.state.get("artifacts_status", {}).get(art_id)
                if status not in ("kept", "fed", "given"):
                    results.append((art_id, art))
        return results

    def _get_artifact_hint(self, zone):
        """Compose a dynamic hint about an unresolved artifact in this zone.

        Resolves artifact location at runtime and combines room/holder context
        with the artifact's hint_sensory field.
        """
        if not zone:
            return None
        for art_id, art in self.artifacts_db.items():
            status = self.state.get("artifacts_status", {}).get(art_id)
            if status in ("kept", "fed", "given"):
                continue
            loc_type, art_zone, context = self._locate_artifact(art_id)
            if art_zone != zone:
                continue
            sensory = art.get("hint_sensory")
            if not sensory:
                continue
            # Compose hint based on where the artifact actually is
            if loc_type == "room" and context:
                room_name = context.name if hasattr(context, 'name') else str(context)
                prefix = "" if room_name.lower().startswith("the ") else "the "
                return f"In {prefix}{room_name} — I noticed {sensory}."
            elif loc_type == "npc":
                npc = self.npcs_db.get(context, {})
                npc_name = npc.get("name", context)
                return f"Someone called {npc_name} has {sensory}."
            elif loc_type == "inventory":
                return f"I saw {sensory} — but someone already took it."
        return None
