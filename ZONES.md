# Contribute one zone

A **zone** is a whole playable area. It might be a derelict, a drifter or a chunk torn from another world. A player should see the cut and guess what used to be there. Leave a loose end from an old tale. The player can solve the puzzle without knowing the tale.

## Claim a zone

Check [#165](https://github.com/eleanorkonik/voidnodes-mud/issues/165), the issue list and open PRs first. Claim one zone issue with your handle, branch, zone ID, landing clue and artifact. Own the trip from first sight to the choice at home. Give each zone its own PR. Leave the opening, other zones and shared tables alone.

## Build the trip

Copy [the ferry](data/zones/added/last_ferry.json) and [its test](test_zone_ferry.py). Name your files `data/zones/added/<id>.json` and `test_zone_<id>.py`. Only these two files are needed for a trip like this. No registration step.

- Match the filename to the zone ID. Give each room and the artifact a unique ID with your own prefix. Keep IDs stable once shipped. Old saves retain their rooms and choices.
- Write a short landing clue. Put a distinct phrase from it in the aspect text. SEEK matches those words. Test that the clue reaches only your zone. Avoid a new light with the same name as an old one.
- Give the entry room an exit to `skerry_landing` for SEEK HOME. Link the other rooms both ways. Make every room reachable and give it a way back. List each room once in the map grid as [row, column, room ID]. Use existing item IDs for scavenging and loose items.
- Give the player a reason to look closer. Use short words and vivid clues. Let each discovery raise a question. Avoid directions that reveal the answer.
- Put the artifact in one room via its location. It does not go in the room's items list. Use a clear name that works with LOOK, TAKE, KEEP and FEED. Describe both outcomes on inspection. FEED gives mote_value once. KEEP installs the find. Pick one reward below. For a different mechanic, scope the engine work separately.
- In the PR report the growth offered and what a steward gains by keeping the find. Check the campaign budget in #165. Do not assume every find will be fed.

## Give a kept find a job

Use `"keep_items": ["rope", "rope"]` for a one-time delivery to the landing pad. For a lasting benefit, omit that field and put this in the artifact instead.

```json
"daily_bonus": {"action": "upgrade", "text": "The old brace holds the beam firm."}
```

Use `craft` or `upgrade` (including gardens), or `fish` for a fishing line artifact. Fish spots declare `"resources": {"fish_water": "wild"}` in a room; a cast gives food or a live pair to stock the home fish pond. A fishing bonus is shared once a day on the first valid cast. Use `heal` for medicine finds: the first actual Lore treatment roll at home gets +1. An injury and its normal cure item are still required; no charge on a refused action. The first eligible roll at home gets +1. A failed roll counts. Missing materials cost nothing. Each find works once a day across the whole world. Only one find helps per roll. Further finds wait for the next roll. Describe the choice in the artifact description and the result in `keep_effect`.

## Block a path until something changes

Put the direction in the room's `locked_exits` only. Keep a way back open. Give the player a clue about the cause.

```json
"locked_exits": {
  "east": {
    "target": "mill_loft",
    "condition": "cleared:mill_yard",
    "locked_desc": "A rat in the yard grips the lift rope."
  }
}
```

Use `visited:mill_yard` to require a visit, or `cleared:mill_yard` to require a visit with no foes left. Both refer to rooms in this zone. The first trip through opens that exit for everyone. Check that the player can reach the yard first.

For a fight, put enemy definitions in the zone's `enemies_data` array. See the rat in [the debris field](data/zones/debris_field.json) for the existing combat fields. Prefix each enemy ID with your zone ID. List that ID in the room's `enemies` array. Keep the entry safe. See [tests for both gates and rewards](test_zone_rules.py) for a complete example. Test the route with a fresh save when changing a zone.

## Prove it works

Use temporary slots. Test the clue, detour, map, retrieval, return, both choices in separate worlds, reload while carrying and reload after the choice. Try taking both rewards. Verify a world from before your zone was added. Run `python3 -m unittest discover`. Record test results and any blind human feedback separately. Never attach saves. Keep solutions in tests, out of the player guide.

### Open a path with a find

Use a condition like `"carry:wire"` in a locked exit. Put the item in a reachable room and in the zone's scavenge pool so a lost item can be replaced. Hint at what it does. The first crossing opens the way for everyone. The item stays in the pack. An optional `open_text` plays once on crossing. Test LOOK, a blocked attempt, the right item, a reload, then a trip back without the item. See Storm Crag.

## Give a zone a mystery

See Apple Slope and test_mysteries.py. Put a mystery in the zone file with a title, ordered steps and an after line. Each step has a room, a prompt for LOOK, a question for QUESTS, an optional hint shown by HINT, details keyed by things to inspect, answers, misses, miss_text and success. Use a visible clue, a fair wrong guess and a result the player can see. Keep the clue in a room the player can reach before solving the step.

The game compares lowercase phrases without articles. USE and SAY accept the answer itself. Include natural phrases such as “point at gold apple” when the prompt asks players to point. Existing commands keep their meanings. Test every phrase through the actual parser. Only step numbers and status go into the quest journal. Solving is shared by everyone in the world.

A locked exit with condition `solved:your_zone_id` opens on completion. Leave a route home open throughout. For optional stories, leave all routes open. Test saving mid-mystery, the wrong answer, help on request, revisits and both artifact choices. Set trail to a short group name when adding related zones. SEEK still takes the zone name.

## Graft a habitat

A natural habitat can opt in with `"graft": {"cost": 40, "habitat": "freshwater", "needs_pond": true}` at zone level. Non-aquatic habitats omit `needs_pond`. It must have one path home from its entry and a wild-water room if it needs a pond. After the mystery and artifact are resolved, the seed must have reached 75 lifetime motes. Both people need to be safely home, and the steward stands where the new habitat will join (at a stocked fish pond for freshwater). `GRAFT <zone>` previews cost and open directions; `GRAFT <zone> <direction> <cost>` agrees to pay. Leave at least two motes after spending. The old rooms, quest and artifact remain; the entry path becomes a real walk inside the bubble for both roles, not a void trip. No rejoining, duplicate artifact or beacon. Keep the zone’s original ID for its map and saves.
