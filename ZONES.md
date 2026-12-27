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
- Put the artifact in one room via its location. It does not go in the room's items list. Use a clear name that works with LOOK, TAKE, KEEP and FEED. Describe both outcomes on inspection. FEED gives mote_value once. KEEP installs the find and puts the nonempty keep_items list on the landing pad once. For a different mechanic, scope the engine work separately.
- In the PR report the growth offered and what a steward gains by keeping the find. Check the campaign budget in #165. Do not assume every find will be fed.

## Prove it works

Use temporary slots. Test the clue, detour, map, retrieval, return, both choices in separate worlds, reload while carrying and reload after the choice. Try taking both rewards. Verify a world from before your zone was added. Run `python3 -m unittest discover`. Record test results and any blind human feedback separately. Never attach saves. Keep solutions in tests, out of the player guide.
