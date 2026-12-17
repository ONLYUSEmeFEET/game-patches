# Castlevania: Symphony of the Night Reborn (v0.2)

A hardware-compatible restoration patch for the unreleased 1998 Tiger Game.Com prototype of *Castlevania: Symphony of the Night*. It restores full battery-backed Save Room saving, fixes movement and transformation controls, repairs boss and relic bugs, and cleans up dialogue typos natively on original hardware.

*AI Disclosure: Developed with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity.*

<p align="center">
  <img src="screenshots/title_screen.png" alt="Castlevania Symphony of the Night Reborn Title Screen">
</p>

## Screenshots

| Castle and Moon Start Screen | Fixed Dracula and Richter Dialogue |
| :---: | :---: |
| ![Castle and Moon Start Screen](screenshots/new_game_moon.png) | ![Dracula Dialogue](screenshots/dracula_dialogue.png) |

| Alucard at the Castle Entrance | Shield and HUD in Gameplay |
| :---: | :---: |
| ![Alucard in Castle](screenshots/alucard_castle.png) | ![Alucard Shield Gameplay](screenshots/alucard_shield.png) |

## What's New in Reborn

- **Restored Battery-Backed Saving:** Visiting a Save Room coffin now saves your room, stats, equipment, relics, and completion percentage cleanly to Game.Com NVRAM. Opening **Password** on the Title Screen auto-fills all 8 password icons from your saved file so you can press `A` to jump straight back in.
- **Isolated Save Slot:** Uses its own `CV REBORN` save ID so your Reborn progress never overwrites original prototype saves.
- **Better Movement and Air Control:** Removes the sluggish walk startup freeze, increases walk speed, improves jump arcs and double-jump timing, and adds responsive midair and falling steering when holding Left or Right.
- **Easier Transformations and Split Pause Menus:** Press `Pause` for the Inventory menu and `D + Pause` for the Map. Press `D` to transform into the Bat (falling back to Mist if you only have Mist), or press `Down + D` or double-tap `D` for Form of Mist. Bat and Mist move faster with balanced MP drain.
- **Reliable Spells from Level 1:** All 4 spells are usable and listed in **Pause -> Spells** from Level 1 with easier cardinal D-Pad inputs and a wider timing window.
- **Fixed Relics, Bosses, and Subweapons:** Reorders item spawns across 14 rooms (including *Soul of Bat* in the Long Library) so relics never vanish behind candles or hearts. Sets Richter Belmont's HP to 800 with a working defeat handler, prevents the Bat Familiar from breaking Dracula's intro cutscene, fixes Stopwatch duration, and widens the Axe arc.
- **Dialogue and Menu Typo Fixes:** Fixes 32 typos across the opening crawl and character dialogue plus menu and item errors (including *Elixir*, *Sirloin*, *Tetra Spirit*, and *Ring of Vlad*).

## How to Play

*Note: No game files are included here. You need your own copy of the unreleased Castlevania: Symphony of the Night Tiger Game.Com prototype ROM.*

1. Download [`Castlevania - Symphony of the Night Reborn-v0.2.bps`](Castlevania%20-%20Symphony%20of%20the%20Night%20Reborn-v0.2.bps) (recommended) or the `.ips` patch from this folder (or from [ROMhacking.net](https://www.romhacking.net/hacks/10396/)).
2. Open [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/) in your browser or launch [Floating IPS (Flips)](https://www.romhacking.net/utilities/1040/).
3. Load the patch and your unmodified `Castlevania - Symphony of the Night (Unknown) (Proto).tgc` ROM to save the patched file.
4. Play in **[Cub Spiele.Com](https://github.com/ONLYUSEmeFEET/Cub-Spiele.Com)**, RetroArch (`cubspielecom-libretro`), or on original Tiger Game.Com hardware.

## Good to Know

- In **Cub Spiele.Com**, placing the original prototype in your ROM library makes **Castlevania - Symphony of the Night Reborn** appear automatically and auto-patch on launch.

## Technical Details

For Sharp SM8521 NVRAM IDs, object slot allocator hooks, movement constants, and reverse-engineering findings (`docs/cv_findings.md`), read [`docs/internals.md`](docs/internals.md).

---

Created by [ONLYUSEmeFEET](https://github.com/ONLYUSEmeFEET) with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity. Tested on Cub Spiele.Com and Sharp SM8521 hardware.
