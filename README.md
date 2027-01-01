# Voidnodes MUD

Want to help? Start with the [issue queue](https://github.com/eleanorkonik/voidnodes-mud/issues/1), [contributor guide](AGENTS.md), and [design principles](DESIGN.md).

A text-based adventure game you play by typing commands in your terminal. No graphics, no mouse — just you, a blinking cursor, and the scraps of other worlds drifting through the void. Scavenge what you can. Bring it home to grow your skerry.

**Today**, one player can switch between two characters. **The alpha goal** is for 1–4 people to share a world. Take turns at one terminal or play live from separate terminals. Each person can play either role and switch off. Both roles should be fun on their own. A couple or family can share one skerry, stop for the night and come back to it. Persistent hosting and trade between friends’ separate worlds are later goals.

**Sevarik** explores dangerous zones full of enemies, survivors, and magical artifacts. **Miria** stays home on the skerry, where she builds, crafts, and manages the people Sevarik brings back. You can switch between them when it is safe.

The game uses dice rolls behind the scenes (like a tabletop RPG), so the same fight or conversation can play out differently each time. There's no single right path — explore zones in any order, recruit who you want, and decide whether to keep powerful artifacts or sacrifice them to grow your living World Seed.

## Getting Started

See [Your first trip](PLAY.md) for a short walk through the game.

**Requirements:** Python 3.10+ (no other dependencies needed)

```bash
# Clone the repo
git clone https://github.com/eleanorkonik/voidnodes-mud.git
cd voidnodes-mud

# Play!
python3 main.py
```

The game starts with a tutorial that teaches you the basics: how to move, fight, talk to your World Seed, and explore. Type commands and hit Enter. If you get stuck, type `HELP`.

## Basic Commands

Moving around:
- `GO NORTH` (or just `n`, `s`, `e`, `w`, `u`, `d`)
- `LOOK` to see where you are (or just `l`)
- `MAP` to see a map of the area

Interacting with things:
- `TAKE` something, `DROP` it, `USE` it
- `INVENTORY` to see what you're carrying (or just `i`)
- `TALK` to NPCs you meet

Exploring (as Sevarik):
- `SEEK` to launch into the void and find new zones
- `ATTACK` / `DEFEND` in combat
- `RECRUIT` to try convincing NPCs to join you
- `SCAVENGE` to search defeated areas for materials
- `PROBE` artifacts to learn what they do

Building (as Miria):
- `CRAFT` items from materials
- `BUILD` new rooms for the skerry
- `ASSIGN` NPCs to jobs
- `RECIPES` to see what you can make

Other:
- `STATUS` to check your character's condition
- `SWITCH MIRIA` or `SWITCH SEVARIK` to change who you play
- `SAVE` / `QUIT` (the game also auto-saves)
- `REST` as Miria to sleep until the next day. A trip home also starts a new day.

## What's the World Seed?

The World Seed is a living magical entity that anchors your skerry. You grow it by feeding it materials (called motes). As it grows through 5 stages, it unlocks new abilities and communicates more. Taking care of the seed is the closest thing the game has to a main quest.

## The Zones

Each world draws four places at a time. At the pad, use `SEEK` to see them. `SEEK FARTHER` lists the places you will lose if you move on. Only a visit saves a path. Here are some places you may see.

1. **Debris Field** (easy) — A wrecked ship floating in the void. Watch out for rats and automatons.
2. **Coral Thicket** (medium) — A bioluminescent ecosystem. Stranger creatures here.
3. **Frozen Wreck** (hard) — An ancient ship locked in void-ice. The biggest challenges and choices.
4. **Verdant Wreck** — Roots block the path. Can you find a way through?
5. **White Steps** — The sun beats down. A white feather sticks to your hand.

## For Parents

This game is played entirely in the terminal. Kids will practice:
- **Typing commands** and reading text output
- **Problem-solving** — combat uses a dice system where they need to manage resources (fate points, stress boxes, consequences)
- **Reading comprehension** — the game communicates entirely through text descriptions
- **Decision-making** — keep a powerful artifact vs. sacrifice it for the greater good, fight vs. sneak, who to recruit

There's no inappropriate content. Combat is abstract (stress boxes and consequences, not gore). The tone is adventure/fantasy — skerries and old wrecks, magical seeds, void exploration.

The game saves automatically. Kids can quit anytime with `QUIT` and pick up where they left off.

## How Combat Works

The game uses FATE dice — four dice that each show -1, 0, or +1. Your roll plus your skill bonus vs. the difficulty determines success. Characters have aspects (like personality traits) that can boost a roll for 1 fate point. A listed skill gets +2, others get +1. With no list, all skills get +2. Damage fills stress boxes, then escalates to consequences. It's the same system used in tabletop RPGs like Fate Core, simplified for solo play.

## Project Structure

```
main.py          # Game loop and core logic
commands/        # Command handlers (combat, movement, items, NPCs, etc.)
engine/          # Game systems (dice, display, saving, tutorial, maps)
models/          # Data models (characters, rooms, items, world seed)
data/            # All game content as JSON (zones, NPCs, items, recipes)
saves/           # Your save files (gitignored)
```

The game is pure Python 3 stdlib with no external dependencies. All content (NPCs, zones, items, recipes) is data-driven via JSON files, so it's easy to mod.

## Status

This game was built mostly by [Claude](https://claude.ai) (Anthropic's AI) with direction from a human who loves MUDs and tabletop RPGs. It's very much a work in progress — expect rough edges, incomplete features, and the occasional bug. Contributions and feedback welcome!

## License

MIT — do whatever you want with it. See [LICENSE](LICENSE) for details.
