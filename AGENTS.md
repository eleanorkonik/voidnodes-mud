# Help build Voidnodes

Start with [issue #1](https://github.com/eleanorkonik/voidnodes-mud/issues/1). It lists ready tasks, dependencies and later work. The first goal is a full trip, a rescue, a job at home and another trip after saving.

Want to add a whole **zone**? See [Build a zone](ZONES.md) for a working example, tests and claim steps.

## Pick a task

1. Check the issue thread, assignees, open PRs and current main. Pick an unclaimed ready task. Leave a comment with your handle, scope and branch. Recheck before editing. The first active claim takes priority.
2. Use a branch such as `issue-4-tutorial` from current main. A fork works too. Keep unrelated changes out. If you need the same files as another contributor, agree on a split in the issue first.
3. If blocked, post what you tried and what remains. Release your claim if you stop. Report new bugs with steps, expected result, actual result and revision. Link them to #1.

## Make it playable

Read [DESIGN.md](DESIGN.md) before changing what players see or do. If the game suggests an action in natural language, it should understand that action. Test the words a player would type back, including a nearby case that should behave differently.

- Use Python 3.10+ and the standard library. Run `python3 main.py` in a clean copy. See [PLAY.md](PLAY.md) for a walkthrough unless doing a blind test.
- Aim for US grade 3 in prompts, errors, help and story. Use short words and vivid details. Keep the puzzle deep. Preserve the original opening, including its voice and BOND prompt. Keep the scrolling terminal and typed commands. Put syntax in HELP and one optional clue in HINT. Avoid pop-ups, suggested moves, puzzle answers and advance notice of routes or rewards.
- Use roles and stable IDs. Tuft, Miria and Sevarik are defaults. Recruit people on the skerry and assign jobs.
- Give players clues they can use without knowing an old story. Let choices have visible effects.
- Preserve older worlds. Use temporary saves and synthetic data. Never post real saves, private notes or personal details.
- Design for 1–4 people sharing a world. Support both shared-terminal turns and simultaneous play on separate terminals. Everyone can choose either role, stay with it or switch. Give each role its own goals, hard choices and visible results. Test a couple and a family of four. Give each person a decision that changes another player’s options. Never tie roles to gender or age. Save the shared session between visits. Always-on hosting and trade between worlds come later. See [the role and group tests](DESIGN.md#11-let-one-to-four-people-play-either-side).

## Hand off your work

Run `python3 -m unittest discover` from the repo root. Add a regression test for a fix. Try the changed commands with a fresh save and reload it. Tests can patch `engine.save.SAVE_DIR` to a temporary folder as in `test_alpha.py`.

Open one focused PR with `Closes #N`, test results, play steps and known gaps. Link it on the issue. Leave integration to the maintainer. For playtest-only tasks, post a short report on the issue. Say whether a person or an agent played.

## Find work and track progress

- [Ready for help](https://github.com/eleanorkonik/voidnodes-mud/issues?q=is%3Aissue+is%3Aopen+label%3Aready+label%3A%22help+wanted%22) · [Good first issues](https://github.com/eleanorkonik/voidnodes-mud/issues?q=is%3Aissue+is%3Aopen+label%3Aready+label%3A%22good+first+issue%22) · [Milestones](https://github.com/eleanorkonik/voidnodes-mud/milestones)
- Check the thread even when a task says `ready`. A new claim can arrive before the next label update. You can claim by comment without permission to edit labels.
- Maintainers use one priority (critical, high, normal, later), one effort (small, medium, large) and an area (engine, exploration, farming, interface, story or release). The Playable alpha milestone covers the first release. Deferred work goes in After alpha.
- Move a task from `ready` to `claimed` on a claim and to `needs review` when a PR is ready. Use `blocked` for missing dependencies. Reserve `help wanted` and `good first issue` for available work. Remove availability labels on closure.
- GitHub Actions runs discovery on Python 3.10 and 3.12 for PRs and pushes to main. Check both jobs before merging.
