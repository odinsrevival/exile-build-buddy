# Exile Build Buddy

A small overlay for **Path of Exile 2** that sits on top of the game while you level. It shows:

- **Route:** the campaign zone by zone. It follows you through the game's log and ticks off where you've been.
- **XP:** the XP penalty for your level and the zone you're in.
- **Skills:** your build's skills and supports for each part of the game, with level-up reminders.
- **Item check:** Ctrl+C an item in the game and it says whether it's an upgrade for your build, with mod tiers.

You can add a build from a Maxroll guide, a Path of Building code, or a Mobalytics build file. The buddy can also write poe2filter.com rules and vendor search text for each build.

## Download

**[Download the latest Exile-Build-Buddy.exe](https://github.com/odinsrevival/exile-build-buddy/releases/latest)**

It's one file and needs no install: put it in a folder of yours and double-click it. Set the game to Windowed Fullscreen so the overlay can stay on top.

Windows will warn the first time ("Windows protected your PC") because the .exe isn't digitally signed. Click **More info**, then **Run anyway**.

Your settings, progress and added builds are kept in `%APPDATA%\Exile Build Buddy`. So you can move the .exe, and updating it never touches them.

## Updates

Settings > **Updates** shows your version. **Check for updates** asks GitHub for the newest one; **Update and restart** downloads it, checks it against the release's checksum, swaps it in and reopens. By default it also checks once a day when it starts and shows a banner when there's a new version. Nothing downloads until you click.

## Is it allowed?

It only **reads** the game's log file (`logs\Client.txt`) and the clipboard right after you press Ctrl+C on an item. It never presses keys or clicks for you, never reads game memory and never changes game files. It goes online only to read a build you ask for and to check GitHub for a newer buddy. Grinding Gear Games never approves any tool in advance, so as with every overlay, use it at your own risk.

## The full guide

[Guide.txt](Guide.txt) covers everything: the tabs, adding builds, the filter rules, the vendor searches and how the item score works.

## Credits

- **Route:** follows [Maxroll's Path of Exile 2 campaign guide](https://maxroll.gg/poe2/getting-started/path-of-exile-2-campaign-guide) for Acts 1 to 4. Acts 5 and 6 were put together from [RaidDex](https://raiddex.com/en/path-of-exile-2/guides/act-5), [Overgear](https://overgear.com/guides/poe-2/act-6-walkthrough/), [KeenGamer](https://www.keengamer.com/articles/guides/poe-2-1-0-act-5-walkthrough-all-bosses-quests-and-rewards/), outputlag.com and gamertagmythras.com.
- **Included builds:** each comes from its guide, linked in the buddy's Build info:
  - Poison Shadow / Infiltrator and Explosive Bleed Master at Arms by p4wnyhof (Mobalytics)
  - Poisonburst Arrow Pathfinder, Poisonburst Arrow Acolyte of Chayula and Essence Drain Lich (Maxroll)
  - Permafrost Bolt Witchhunter by aer0 (Maxroll planner)
  - Ice Nova Chronomancer by Phalanx (Mobalytics)
- **Look:** the colours, layout and several ideas come from [P4wny PoE2 Companion](https://github.com/P4wnyhof/p4wny-poe2-companion) by P4wnyhof (MIT licence).
- **Gem, item and mod names:** made from [Path of Building Community (PoE2)](https://github.com/PathOfBuildingCommunity/PathOfBuilding-PoE2)'s data (MIT licence; see [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt)).

Not affiliated with or endorsed by Grinding Gear Games. Path of Exile is a trademark of Grinding Gear Games. No game art or logos are used.

## For developers

- **Run from source:** `python python/exile_buddy.pyw` (Python 3 with tkinter). Run this way, saves stay in `buddy_saves/`.
- **Tests:** `python tests/run_all.py`. A few tests use guides' build exports, which aren't in the repository. Those tests stop at that point and say so.
- **Release:** add a `## vX.Y.Z` section to [CHANGELOG.md](CHANGELOG.md), set `VERSION` in `python/buddy_version.py`, commit and push to `main`. GitHub Actions tests it, builds the .exe on Windows and, since that version has no release yet, publishes release vX.Y.Z, which is what the buddy updates from.
- **Name tables:** after a patch, run `python tools/make_tables.py <PathOfBuilding-PoE2 checkout>` to remake `python/game_names.txt`.
