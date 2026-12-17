# Rampage: World Tour Unleashed (Game Boy Color)

An enhancement patch for the 1998 Game Boy Color release of *Rampage: World Tour*. It expands the Title Screen with new Difficulty settings, a Skip World Tour toggle, and a 134-city Stage Select so you can customize any run right from the start menu.

*AI Disclosure: Developed with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity.*

<p align="center">
  <img src="screenshots/title_options.png" alt="Rampage World Tour Unleashed GBC Main Menu">
</p>

## Screenshots

| Custom Options (Hard, Skip World Tour, City Select) | Monster Select |
| :---: | :---: |
| ![Custom Unleashed Options](screenshots/options_custom.png) | ![Monster Select](screenshots/monster_select.png) |

| City Destruction Gameplay | Smashing Buildings Under Helicopter Fire |
| :---: | :---: |
| ![City Gameplay](screenshots/city_gameplay.png) | ![City Action](screenshots/city_action.png) |

## What's New in Unleashed

- **Difficulty Selector (`Easy`, `Normal`, `Hard`):** Choose your preferred challenge right on the main menu. Easy halves incoming damage, Normal keeps original damage, and Hard raises incoming damage by 1.5x. Two-player link-cable matches stay synced to Normal.
- **Skip World Tour Toggle (`No` / `Yes`):** Turn on Skip World Tour to play straight through the USA cities without detouring into the foreign World Tour stages.
- **134-City Stage Select (`Start at Level`):** Pick any of the game's 134 cities right on the main menu to jump straight into your favorite stage. Hold Left or Right to scroll smoothly through city names.

## How to Play

*Note: No game files are included here. You need your own clean copy of Rampage - World Tour (USA, Europe) for Game Boy Color.*

1. Download [`Rampage - World Tour Unleashed.ips`](Rampage%20-%20World%20Tour%20Unleashed.ips) from this folder (or from [ROMhacking.net](https://www.romhacking.net/hacks/10378/)).
2. Open [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/) in your browser or launch [Floating IPS (Flips)](https://www.romhacking.net/utilities/1040/).
3. Load the `.ips` patch and your clean `Rampage - World Tour (USA, Europe).gbc` ROM to save the patched file.
4. Play on **SameBoy**, **Gambatte**, **mGBA**, an **Analogue Pocket**, or a Game Boy Color flashcart.

## Technical Details

For Game Boy SM83 assembly hooks, Bank 15 menu routines, WRAM layout, verified checksums, and build scripts, read [`docs/internals.md`](docs/internals.md).

---

Created by [ONLYUSEmeFEET](https://github.com/ONLYUSEmeFEET) with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity. Original game by Midway Games Inc. and Digital Eclipse (1998).
