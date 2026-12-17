# Tails Pocket Adventure (v3.4)

A Neo Geo Pocket Color ROM hack of *Sonic The Hedgehog: Pocket Adventure* that makes Miles "Tails" Prower playable across Single Player mode. It adds balanced flight with fatigue mechanics, custom NGPC-style sprites, a new Tails title screen, full Special Stage conversion, and Sonic-and-Tails Tornado role swaps.

*AI Disclosure: Developed with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity.*

<p align="center">
  <img src="screenshots/title_screen.png" alt="Tails Pocket Adventure Title Screen">
</p>

## Screenshots

| Playable Tails in Neo South Island | Midair Flight with Custom Sprites |
| :---: | :---: |
| ![Playable Tails Stage 1](screenshots/stage1_start.png) | ![Tails Flying](screenshots/tails_flying.png) |

| Sky Chase (5-1) Tornado Pilot Swap | Flight Over Rings and Palm Trees |
| :---: | :---: |
| ![Sky Chase Tornado Swap](screenshots/sky_chase_tornado.png) | ![Tails Flying Over Stage](screenshots/tails_flying_2.png) |

## What's New Over the Original Game

- **Playable Tails with Flight and Fatigue:** Start Single Player as Tails instead of Sonic. Press `A` again while airborne to fly, and tap or hold `A` to ascend for up to 5 seconds. Once stamina runs out, Tails enters a tired descent with slower propeller audio and cannot attack midair until he lands, bounces off a spring, grabs a bar, or takes damage.
- **Custom NGPC-Style Flight Sprites:** Features clean, shimmer-free flying and tired animations matched to the Neo Geo Pocket Color art style, with upward and downward flight attack hitboxes while active.
- **Brand-New Tails Title Screen:** Features a hand-drawn Tails portrait popping out of the unbroken gold star ring with eye-blinking animation and an orange **TAILS POCKET ADVENTURE** logo. Press **Option** on the Title Screen to jump straight into the Debug and Level Select menu.
- **Full Special Stage Conversion:** Replaces Sonic in the half-pipe Special Stages with behind-view Tails running sprites across every angle, a clean orange Spin Ball, custom Win and Lose poses, and updated **TAILS GOT A CHAOS EMERALD!** banners on both the half-pipe and Results Tally screens.
- **Tornado, HUD, Goalpost, and Title Card Art:** Sonic pilots the Tornado in Sky Chase (5-1) and the ending cutscene while Tails rides on the wing. Lives icons, 1UP monitors, Act Goalposts, and Level Title Card silhouettes all feature custom Tails art.

## How to Play

*Note: No game files are included here. You need your own clean copy of Sonic The Hedgehog - Pocket Adventure (World) for Neo Geo Pocket Color.*

1. Download [`Tails Pocket Adventure v3.4.bps`](Tails%20Pocket%20Adventure%20v3.4.bps) from this folder (or from [ROMhacking.net](https://www.romhacking.net/hacks/10425/)).
2. Open [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/) in your browser or launch [Floating IPS (Flips)](https://www.romhacking.net/utilities/1040/).
3. Load the `.bps` patch and your clean `Sonic The Hedgehog - Pocket Adventure (World).ngc` ROM to save the patched file.
4. Play in **Ares**, **Mednafen / RetroArch (Beetle NeoPop)**, or on real NGPC hardware via a flashcart.

## Good to Know

- **Quick Controls:** Press `A` in midair (from a jump or roll) to start flying. Press **Option** on the Title Screen to open the Debug and Level Select menu.

## Technical Details

For TLCS-900/H assembly hooks, WRAM addresses, Special Stage metasprite remapping, OAM sprite budgets, and verified checksums, read [`docs/internals.md`](docs/internals.md).

---

Created by [ONLYUSEmeFEET](https://github.com/ONLYUSEmeFEET) with AI assistance from Gemini 4 (Gemini 4 Neon) in Google Antigravity. Original game by SNK, Dimps, and Sega.
