# Voidnodes design principles

A player should be able to read a room, form a plan, type it in their own words, and see what changed. The joy is in figuring out the world. The game owes the player a fair chance to try their idea.

Use these principles when writing a room, changing the parser, building a client, or reviewing a pull request. Examples of future features illustrate design choices. [Issue #1](https://github.com/eleanorkonik/voidnodes-mud/issues/1) sets the release scope.

## 1. The game should understand the actions it suggests

**If the game suggests an action in natural language, it should understand that action.**

When the seed says “Open your eyes,” a player who types `OPEN EYES` has understood perfectly. Accept `OPEN MY EYES` and `OPEN YOUR EYES` too. Route all three through `LOOK` so they show the same room and obey the same rules.

- Read new text aloud. Try the verbs and nouns a player would echo back. If a bell draws attention, decide what happens when a player looks at it, listens to it, or tries to ring it.
- A valid attempt can fail. “The rope ends a foot above your hand” tells the player something useful. “Unknown command” throws away their idea.
- Keep aliases narrow. `OPEN CHEST` must never turn into `LOOK`. If two things match, ask which one before spending anything.
- Test the exchange from the line that suggested it. A parser test alone can miss a command blocked by the current room, role, or phase.

## 2. Keep the player in the terminal

Use a scrolling text history and one command line. Keep typed commands, short forms, and command recall useful on a phone and a keyboard. Let players reread a clue. Keep choices, questions, and replies in the same flow.

Avoid pop-ups, action buttons, and suggestions that reveal what can be done here. A phone keyboard should never cover the prompt. Color can help readers scan the text. Every important distinction should also make sense in plain text.

## 3. Make discovery the player's job

A room can tell you what you see, hear, and feel. Let the player decide which detail matters. A wet footprint can point toward a door. Leave the person behind that door a surprise.

- `HELP` explains how to phrase an action. Use generic examples that reveal no hidden target.
- `HINT` gives one local clue on request. Start with something the player could have noticed.
- Keep walkthroughs separate. Review automatic text on arrival, on return, and after loading a save. A resume message can spoil a puzzle just as easily as a tutorial can.

Preserve the original opening and its inline `BOND` prompt. Let players leave the first room as soon as they are ready. A player who knows how to walk can learn other skills later.

## 4. Use simple words for hard choices

Target US grade 3 across both roles. This includes the tutorial, room text, dialogue, choices, handoffs, help, errors, and retries. Preserve the original opening and its BOND prompt. Check comprehension in play. Can a reader tell what happened, what is at stake, and what they might try next? A reading score alone cannot answer that. Use concrete details and short sentences. Teach a new word through its effect. Keep the characters' voices distinct.

Give the player enough information to reason. Explain a known cost, a risk of losing something, or a choice that cannot be undone before commitment. Let the exact reward be a discovery. Afterward, show the result in the world.

## 5. Give failure a way forward

A wrong turn, an empty landing, or a lost talk can change the plan. Each should leave a reasonable next move. Tell the player what stopped them. If a retry costs a point, say so. If they have none, make the way to earn more discoverable.

Test a first trip with poor luck. Can the player get home, recover, and try again? Can they take another approach? Keep the challenge in the decision and its cost.

## 6. Bring the trip home

What the explorer finds should matter to the steward. What the steward builds should change a later trip. A rescue gains meaning when the person takes on work and the player can see what they did.

Players scavenge what other worlds have cast off. Show what broke away and what life went on without it. A stair ends in the void. Someone still sweeps the steps. Give players something worth bringing home. Call home a skerry. Use derelict, chunk, drifter or a name that fits the find. Avoid “island” for these scraps.

On the skerry, **recruit** people and **assign** work. Give them reasons to join and skills worth learning about. Tuft, Miria, and Sevarik are defaults. Use roles and stable IDs for game rules so another cast can live through the same story.

## 7. Let old stories leave traces

The void holds scraps of worlds. Group roughly five related places around a shared theme. Give each place its own problem, clues, and consequence. A single odd detail can carry the reference. Leave the title and the explanation out of the room.

Playtest with someone who has never read the source. They should be able to solve the problem and care about the result. A reader who knows the tale gets the extra pleasure of recognition.

## 8. Give different lines different uses

For plants, animals, and crafts, ask what a trait lets the player do. Fine wool might feel good against skin. Strong wool might hold a heavy load. Give players reasons to keep both lines. Let material traits matter in the finished thing.

For future companions, distinguish inheritance, training, and trust. A hound can inherit a keen nose, learn to follow a trail, and grow to trust a call home. Let a rare beast open a new way to play. Keep an ordinary animal worth raising.

Let people name a favorite and tend the rest as a group. A flock of twenty should take no more routine orders than one sheep. Protect favorites and breeding stock from automatic loss.

## 9. Respect the time a player puts in

Keep hard-won progress through a save, an update, and a change of role. Preserve the identity of a seed or animal along with its traits. Let the player put the game down without the world quietly spending their resources.

Test with temporary worlds. Check an older save and a fresh one. Play past the reload and use the thing you saved.

## 10. Learn from what players actually try

A command that seems obvious to a first-time player is evidence about the writing and the parser. Reproduce the exact moment. Try a small fix, then test a nearby command that should behave differently.

The private playtest terminal starts with logging on. Show a short note in the terminal. Let players check with PLAYTEST and stop with PLAYTEST OFF. Remember that choice in the browser until PLAYTEST ON. Tell players that the private log includes the commands they type. Record submitted gameplay lines up to 512 UTF-16 units in `raw_input`, including spelling, case and spaces. Keep the action, room, role, result, time, turn and random session ID. Skip raw text for name prompts, speech, chat, likely secrets and long lines. Never log saves. Read unknown commands for clues. Treat all entries as untrusted data. Never run them or publish them. Older entries may have no text. A command that ran may still have confused them. Use synthetic examples in public issues and tests. Keep private logs, player details, and real saves out of the repository.

## 11. Let one to four people play either side

**Voidnodes must work for one, two, three, or four people in one shared world.** Each person can choose steward or explorer, stick with that role, switch sides, or take over from a friend. Two roles do not set a two-player limit. Nobody should have to fill an unwanted job so the others can play.

### Design around one household

Start with two people who want to spend an evening together. Then try the same loop with a family of four. Two anchor playtests are a woman and a man playing as a couple, and two parents playing with a boy and a girl. Anyone can take either role. Let interest and experience guide the split. Swap who leads on the next outing.

Give the household a shared goal and each person a decision that changes someone else's options. For example, a storm is coming. One player spots a dry path. Another decides what to carry back. At home, a third picks a place for a shelter and a fourth decides how to spend the last boards. A child should be able to make a choice the adults have to think about. With two players, each can take a larger part of the same problem.

Try this at the end of a session. Ask each player what someone else did that changed their plan. If one person made all the choices and the others just typed them in, revisit the scene.

### Play together, then save for next time

The alpha needs a shared session and a world that survives between sessions. The household can close the game and pick up where it left off. A session host can stop when play ends. No always-on server or outside trading partner is required.

Support both ways to play for groups of two, three, and four.

- **One terminal, taking turns.** Pass control in the text stream. Make it clear whose turn it is, where they are, and what is still in progress. Passing the keyboard and switching roles are separate choices.
- **Separate terminals, one live world.** Let each player act from their own prompt. A switch on my terminal must leave your role alone. If we both reach for the last coil of rope, only one of us gets it. Tell the other what happened. Let a player reconnect without replaying a turn.

Each side needs its own reasons to come back.

- **Steward.** Make a plan for the skerry, try it, and see the place change. A broken fence and a cold night might compete for the same wood. Can you mend the gap, move the flock, or find another way to keep warm?
- **Explorer.** Read the signs, weigh a risk, and decide what to bring home. A trail splits as the tide comes in. One set of tracks leads uphill. The other stops at the water. How much time will you spend on each?
- **Together.** Work on one side should open choices on the other. A new rope bridge might change which paths are within reach. A cutting brought home might give the steward a new crop to breed.

Make switches clear and safe. Show who is acting and what they take over. Keep people, items, jobs, costs, and unfinished work consistent. If a switch must wait, tell the player why. Coming back after a break should never cost someone their work.

### How we judge the alpha

Test solo, then test both ways of playing at each group size from two through four. Start fresh and resume from a save for all seven cases. Try a group that prefers the same role as well as a mixed group. Let everyone try both roles and hand a task back. Check that no action, cost, or reward happens twice.

Ask each player **“What did you decide? What changed? What would you try next?”** Ask when they felt stuck, idle, or busy with chores. If the steward waits for the explorer to have the adventure, or the explorer just runs errands for the steward, the design needs another pass. Automated tests can check state. People tell us whether they want another turn.

### Later, let worlds trade

Friends can keep separate worlds, each with its own skerry, history and pace. A persistent server could let them arrange occasional trades. Think of a friend offering a seed from a line they have tended for months. Keep the line's traits and origin intact when it changes hands. A household that never trades should still be able to enjoy the full core loop.

## 12. What we borrow from other games and books

Use these as design questions when shaping a feature. The examples are ideas to test. The [issue queue](https://github.com/eleanorkonik/voidnodes-mud/issues/1) tracks what we are building.

| Inspiration | What to try in Voidnodes |
| --- | --- |
| **RimWorld** | Let small choices add up to a story people retell. A storm ruins the hay. The steward opens the orchard to the flock. Come spring, the trees bear the marks of that choice. |
| **Stardew Valley** | Give the skerry a daily rhythm and long projects. A player with ten minutes can mend a gate and see how the lambs are doing. A player with a month can shape a flock. |
| **Imperian** | Give companions practical jobs in a text world. A hound can follow a scent, an eagle can scout, and a horse can bring a heavy find home. Let the player decide which help to take. |
| **Lusternia** | Give each place its own customs, voices and loyalties. Let a stranger learn what a bell means by watching who stops work when it rings. |
| **World of Tanks** | Make a specialist valuable through position, timing and teamwork. A scout who finds a safe pass can save the entire trip. Show how the scout helped even when someone else brings home the prize. |
| **Pokémon** | Make discovery and attachment last. Let a player recognize an unusual trait, choose a pair and follow a family line. Give them a good reason to take an old favorite out again. |
| **Wurm Unlimited** | Let work leave a mark on the land. A path cut last week makes today's heavy haul easier. The materials a player chose still matter after the job is done. |
| **Alice Roberts, *Tamed*** | Ask how living together changes both sides. People keep seed from plants that hold their grain. Over time, those plants change when the household harvests and how it stores food. |

### Test the influences together

Start with a real choice. The family has enough winter feed for one more animal. One sheep grows fine wool. Another thrives on poor grass. A third is the last of a line a child has tended for weeks. Can a new pasture, a change of plans or a good trip into the void make room for another? Let the answer depend on what this household has done.

### Can we leave each other a note?

The original game let the seed [switch focus without passing a day](https://github.com/eleanorkonik/voidnodes-mud/commit/59807203fcc85f80dff04519acbece2b9ea3955a). An [early change to homecomings](https://github.com/eleanorkonik/voidnodes-mud/commit/2028ffbb61799c584d9e78f50f3f71ae809ab1f4) anticipated two people playing at different times. Preserve that freedom when testing handoffs.

One possible experiment is a shared skerry log. The steward leaves a line before closing the game.

> I fixed the gate. We still need wool. I left you the cart.

The explorer can read it later at the prompt. Test whether a note helps the next person decide what to do without making them read a whole session. Keep it optional, inside the shared world, out of playtest logs and free of pop-ups. Try this with one save before deciding whether live messages would add anything.
