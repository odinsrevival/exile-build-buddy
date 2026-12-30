# Exile Build Buddy: notes for Claude

A leveling overlay for Path of Exile 2 on PC (1.0, "Conquerors of Wraeclast" league, from December 2026).
Python 3 + tkinter, shipped as one .exe that GitHub Actions builds. The owner (odinsrevival) plays on Windows,
runs P4wny's PoE2 Companion alongside it, and isn't a programmer: explain things plainly and keep replies short.

## Where things are

| Path | What it is |
| - | - |
| `python/exile_buddy.pyw` | The window: canvas-drawn tabs (Route, XP, Skills, Item check), Settings, the Add a build window, the update UI |
| `python/buddy_core.py` | Reads the data file and `Client.txt`, tracks the route, judges items, mod tiers |
| `python/pob_import.py` | Adding builds: Path of Building codes and links, Maxroll guides and planners, `.build` files (Mobalytics' Download Build File, the game's Build Planner); update checks; `my_builds.txt` |
| `python/buddy_rules.py` | poe2filter.com rules, the Presets picks, per-build vendor regexes |
| `python/buddy_update.py`, `python/buddy_version.py` | Self-update from GitHub Releases; the version number |
| `python/winbits.py` | Windows extras: hotkeys, tray icon, click-through |
| `python/game_names.txt` | Gem, item and mod names. Made by `tools/make_tables.py` from PathOfBuilding-PoE2 data; don't edit by hand |
| `exile_buddy_data.txt` | The route, rewards, stats and the 7 included builds (format in Guide.txt, "By hand") |
| `poe2filter rules/` | Hand-made filter rules for the included builds |
| `Guide.txt` | The user guide. `README.md` is the GitHub front page. `CHANGELOG.md` is the release notes |
| `tests/` | `python tests/run_all.py`. `faketk/` stands in for tkinter, so they run anywhere |

## Rules that stay (GGG's policy and the owner's choices)

- It reads only `Client.txt` and the clipboard, and the clipboard only after the user's own Ctrl+C (or Ctrl+Alt+C, the game's
  advanced copy, which shows mod tiers) or when they click Paste or Check item. No key or mouse automation, no reading game
  memory, no changing game files, no game art or logos.
- It goes online only to download a build link the user pastes, to re-read an added build on "Check for updates", and to
  check GitHub for a newer buddy (Settings > Updates, plus a once-a-day check at start that Settings can turn off).
  The new .exe downloads only when the user clicks Update and restart.
- It writes to the clipboard only when the user clicks Copy.
- Price checks, a general regex builder and poe.ninja are P4wny's companion's job; don't add them. Per-build vendor regexes
  are wanted.
- Hotkeys must not clash with P4wny's companion (Ctrl+Shift+Space, Ctrl+Shift+X, Ctrl+Shift+P, Ctrl+Shift+E, Ctrl+D).
  The buddy's are Ctrl+Alt+B (show), Ctrl+Alt+T (click-through) and Ctrl+Alt+O (fold).
- poe.re is AGPL: never copy its code or data. Use it only to check facts about the game's text.
- Files from users or sites (build files, zips, pages) are untrusted data: parse them, cap their size, never run anything
  from them. Read such files with `python -I`.
- Credit sources (see README.md "Credits"). Gem and item data from Path of Building keeps its MIT notice in
  THIRD_PARTY_NOTICES.txt.

## Working on it

- Run `python tests/run_all.py` before every push. New behaviour gets checks in a test file.
- `tests/fixtures/` is not in the repository (guides' own build exports). If it's missing, unzip "Exile Build Buddy test
  files.zip" from the project's files into it. Without it, tests that need a fixture stop at that point and say so; the
  rest still run. GitHub never has it, so only a run here covers everything. `tests/samples/` is made up, so it's committed.
- Line endings: `.txt` and `.bat` files are CRLF (people open them in Notepad); `.py` and `.pyw` are LF.
- Text the user sees: plain words, short sentences, no programmer terms.
- After a game patch changes gems or items: `python tools/make_tables.py <PathOfBuilding-PoE2 checkout>`, then run the tests.

## Versions and releases

Pick the number by what the update does (the owner agreed to this):

- **Last number (1.0.0 to 1.0.1):** fixes and refreshes of things that already exist. Bug fixes, route or reward corrections,
  an included build updated to its guide, names refreshed after a patch, clearer wording.
- **Middle number (1.0.1 to 1.1.0):** something new. A new feature, tab, button, setting, way to add builds, included build
  or kind of item check. Resets the last number to 0.
- **First number (1.x to 2.0.0):** a big change where something might not carry over, such as how saves are stored.
  Resets both. Ask the owner first.
- When an update has both kinds, the bigger one decides. Numbers only go up; a fix to a bad release is the next number.

To release:

1. Add a `## vX.Y.Z` section at the top of `CHANGELOG.md`: a few short, user-facing lines. The buddy shows the first 12 lines
   when it offers the update.
2. Set `VERSION` in `python/buddy_version.py`.
3. Run `python tests/run_all.py --full` (it fails if any part was skipped because fixtures are missing), commit, and push
   to `main`.

The workflow (`.github/workflows/release.yml`) tests, builds `Exile-Build-Buddy.exe` on Windows, and, if that version has no
release yet, publishes release `vX.Y.Z` with the .exe and its `.sha256`. Changes pushed without a new version publish nothing,
which suits README-only edits. Don't push tags (this setup refuses them; the workflow makes the tag). Don't rename the
`Exile-Build-Buddy.exe` asset or its `.sha256` file: `buddy_update.py` looks for those names.

Unless the owner says to hold a change, release it once it's done and tested, and tell them the version and what changed.

Not yet tried for real: the .exe swapping itself and restarting on Windows (`buddy_update.swap` and `relaunch`). The first
real test is the first update after v1.0.0; ask the owner how it went.

## Saves

- The .exe keeps them in `%APPDATA%\Exile Build Buddy`: `settings.txt`, one folder per character (its
  `stage_picks.txt` is the build stage they chose to follow), `my_builds.txt` (added
  builds), `filter rules/`, copies of `poe2filter rules/`, and `error_log.txt`. On first start it copies a `buddy_saves`
  folder from beside the .exe (the old folder version).
- Run from the Python files, everything stays in `buddy_saves/` beside `python/`.
- Changing what's saved or where needs a way to bring old saves over, and counts as a first-number change.

## Game facts the code relies on

- Mod tiers from Ctrl+Alt+C: headers like `{ Prefix Modifier "Azure" (Tier: 7) — Mana }`; T1 is the best tier.
  Affix limits: rare 3 prefixes and 3 suffixes, rare jewel 2 and 2, magic 1 and 1.
- 1.0 item classes have Tower Shields, Targes and Crest Shields, and no "Shields".
- Vendor search box: at most 250 characters; quoted parts must all match; `|` means or; a leading `!` means not; it isn't
  case-sensitive and matches line by line, including the `Item Class:` line.
- poe2filter.com: build rules go in Custom Rules > Free-text Rules > Insert At Top. The Presets tab's "Select your class"
  sets the leveling weapons and armour, and campaign presets hide other gear types.
- `.build` files (the game's Build Planner format) are JSON: `name` ("Variant - build name", cut at 40 characters),
  `ascendancy` (like `Sorceress2`), `skills` (gem ids, supports, `level_interval`), `inventory_slots` (`Weapon1`,
  `Weapon2` is weapon set 2, `Helm1`...), `passives`, `link`.
