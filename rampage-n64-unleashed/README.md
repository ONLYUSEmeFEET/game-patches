# Rampage: World Tour Unleashed 64 (v1.1)

A Nintendo 64 quality-of-life edition of *Rampage: World Tour (USA)*. It replaces Controller Pak saving with cartridge SRAM so your Rumble Pak stays plugged in, skips all pak warning prompts, adds an Unleashed Options menu with 134-city select and damage controls, and expands each monster to 9 selectable colors.

*AI Disclosure: Developed with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity.*

<p align="center">
  <img src="screenshots/title_screen.png" alt="Rampage World Tour Unleashed 64 Title Screen">
</p>

## Screenshots

| Unleashed Options Menu | Save / Load Menu (Auto-Save Enabled) |
| :---: | :---: |
| ![Unleashed Menu](screenshots/unleashed_menu.png) | ![Save Load Menu](screenshots/saveload_menu.png) |

| Monster Select (Cobalt Ape George) | Secret Level (Underworld) with Matching HUD Bar |
| :---: | :---: |
| ![Cobalt George](screenshots/select_cobalt_george.png) | ![Cobalt George in Underworld](screenshots/secret_level_cobalt_george.png) |

## What's New in Unleashed 64

- **Cartridge SRAM Saving (Keep Your Rumble Pak Plugged In):** Replaces clunky Controller Pak saving with automatic cartridge SRAM. Skips all Controller Pak and Rumble Pak swap nag screens on boot and between cities.
- **Automatic Boot-Load and Auto-Save:** Silently loads your saved options, controller bindings, Unleashed settings, and all 15 High Scores on boot. With Auto-Save enabled by default, exiting Options, Controller Config, or clearing a city saves everything automatically, including custom monster colors.
- **Unleashed Options Menu:** Select **UNLEASHED** from the Main Menu to configure:
  - **City Select:** Start a New Game on any of the 134 cities, including USA, Foreign, and all 5 hidden secret stages. Press Left or Right to step by 1, or A/Start to jump by 10.
  - **Damage Friends:** Toggle monster-vs-monster Friendly Fire (`OFF` by default blocks punches, throws, kicks, stomps, and specials against teammates).
  - **Damage Scaling:** Control the arcade survival-timer damage ramp across `VANILLA` (carries across cities), `PER CITY` (resets each city), `MILD` (halved bonuses), or `OFF`.
  - **View and Reset High Scores:** Browse George, Lizzie, and Ralph's Top Five leaderboards directly from the menu, or reset them to arcade defaults with a two-press confirmation.
- **9 Selectable Colors per Monster + Matching HUD Bars:** Press Up or Down on Monster Select to pick from 4 original colors plus 5 new custom palettes per monster, each paired with matching HUD health-bar colors.
- **Clean Restore Game and Smarter Defaults:** Resuming via **RESTORE GAME** now shows the City Name intro cleanly, resets scores to `0`, and restores active players to 100% health. SFX and Music start at maximum volume on a fresh boot.

### New Custom Monster Palettes (Slots 4-8)

| Slot | George | Lizzie | Ralph |
| :---: | :--- | :--- | :--- |
| `4` | Cobalt Ape | Classic Godzilla | Silver Werewolf |
| `5` | Yeti / Albino | Burning Godzilla | Blood Moon |
| `6` | Mecha-Kong | Reptar | Jon Talbain |
| `7` | Infernal Ape | Mecha-Lizzie | Dire Wolf |
| `8` | Scarlet Ape | Crimson Rex | Amaterasu |

## How to Play

*Note: No game files are included here. You need your own clean USA big-endian (`.z64`) copy of Rampage: World Tour for Nintendo 64.*

1. Download [`Rampage - World Tour Unleashed 64 v1.1.bps`](Rampage%20-%20World%20Tour%20Unleashed%2064%20v1.1.bps) from this folder.
2. Open [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/) in your browser or launch [Floating IPS (Flips)](https://www.romhacking.net/utilities/1040/).
3. Load the `.bps` patch and your clean `Rampage - World Tour (USA).z64` ROM to create the patched file.
4. Play on **Ares**, **Simple64**, **mupen64plus-next**, or real N64 hardware via **EverDrive-64** or **SummerCart64**. No Expansion Pak is required.

## Good to Know

- Modern emulators and flashcarts detect 32 KB SRAM with Rumble Pak automatically. If an older emulator ignores the homebrew save header, manually set Save Type to **SRAM (32 KB)**.

## Technical Details

For MIPS R4300i assembly layout, PI DMA SRAM hooks, N64 Advanced Homebrew Header bytes, arcade survival-timer scaling formulas, and verified checksums, read [`docs/internals.md`](docs/internals.md).

---

Created by [ONLYUSEmeFEET](https://github.com/ONLYUSEmeFEET) with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity. Original game by Midway Games Inc. and Saffire (1997).
