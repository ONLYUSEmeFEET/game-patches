# Rampage: World Tour Unleashed 64 (v1.1)

**Rampage: World Tour Unleashed 64** is a Nintendo 64 ROM hack and definitive quality-of-life edition of **Rampage: World Tour (USA)** by **AJ Ryan (@ONLYUSEmeFEET)**.

Built from the ground up in MIPS R4300i assembly, **Unleashed 64** replaces the N64 version's clunky Controller Pak saving with native **32 KB Cartridge SRAM** (so your Rumble Pak can stay plugged in permanently), skips all obsolete Controller Pak / Rumble Pak nag prompts, adds an **Unleashed Options** menu with **134-City Select** (including all 5 hidden secret stages), **Damage Friends (Friendly Fire)** toggle, **Arcade Damage Scaling** control, **View / Reset High Scores**, **15 new custom monster palettes with matching HUD health bars** (9 colors per monster!), improved **Restore Game** behavior, and automatic boot-load + auto-save of your options, player controller configs, Unleashed settings, and High Scores.

---

## Features

### 1. Native 32 KB Cartridge SRAM Saving (Rumble Pak Always Ready!)
- Replaces the Controller Pak save/load routines with interrupt-safe **32 KB Cartridge SRAM** PI DMA (`N64 Advanced Homebrew Header` enabled for automatic SRAM detection on EverDrive, SummerCart64, Ares, mupen64plus-next, and Simple64).
- **Zero Nag Prompts:** Skips the boot-time Controller Pak/Rumble Pak warning screen, the 15-second Day 1 `"to use a rumble pak, insert it now"` prompt, and the post-city Auto-Save Rumble Pak prompt.
- **Auto-Load on Boot & Auto-Save Everything:** Silently loads your saved Options, player Controller Configs, Unleashed settings, and all 15 High Scores (`George`, `Lizzie`, `Ralph` Top 5) on boot. When **Auto-Save** (now `ENABLED` by default) is on, exiting Controller Config, exiting the Unleashed menu, starting a game, or clearing a city automatically persists your options, controller mappings, Unleashed settings, High Scores, and saved game (including custom monster colors!).
- **Clean Restore Game Flow:** Resuming a saved game via **`RESTORE GAME`** now displays the **City Name intro screen** cleanly (instead of flashing past it), resets every player's **score to `0`**, and restores every active player's **health to maximum (`100%`)**.
- **Clean Save/Load Menu:** Main Menu `CONTROLLER PAK` is renamed to **`SAVE / LOAD`**, with all 5 items cleanly aligned to match the Unleashed submenu.

### 2. Unleashed Options Menu
Select **`UNLEASHED`** from the Main Menu to configure:
- **`CITY`** *(default: `PEORIA`)*: Start a New Game on **any of the 134 stages** (USA, Foreign, and all 5 hidden secret stages). Press **Left / Right** to step by 1, or **A / Start** to jump by 10.
- **`DAMAGE FRIENDS`** *(default: `OFF`)*: Toggle monster-vs-monster Friendly Fire (`OFF` blocks all 6 PvP hit paths: ground punch/grab, air kick, stomp, thrown projectiles, grab/eat combos, and specials).
- **`DMG SCALING`** *(default: `VANILLA`)*: Control the arcade quarter-muncher survival-timer escalation (`player + 0x2C`, which normally adds up to `+1.19 HP` flat bonus damage to every hit after ~2m45s on one life and carries across cities):
  - **`VANILLA`**: Original arcade timer curve (carries across cities).
  - **`PER CITY`**: Keeps the arcade curve within each stage, but resets the escalation timer at the start of every new city.
  - **`MILD`**: Halves all flat escalation bonuses.
  - **`OFF`**: Disables the flat quarter-muncher escalation bonuses completely (keeps spawn grace and baseline damage).
- **`VIEW HIGH SCORES`**: View the official George, Lizzie, and Ralph Top Five High Scores screens directly from the menu (**Left / Right / A** to cycle monsters, **B** to return).
- **`RESET SCORES`**: Two-press confirmed reset (`CONFIRM?` → `ERASED!`) that restores all 15 High Score entries back to the vanilla Midway defaults and saves immediately to SRAM (preserving your saved game and Unleashed options).

### 3. 9 Selectable Colors per Monster + Matching HUD Health Bars
Press **Up / Down** on Monster Select to cycle through **9 colors** per monster (`0–3` vanilla + `4–8` brand-new custom palettes with eyes, teeth, and claws preserved verbatim — plus matching custom RGB555 HUD health-bar fill & border colors!):

| Slot | George | Lizzie | Ralph |
| :---: | :--- | :--- | :--- |
| `0–3` | Vanilla (Brown, Green, Purple, Black) | Vanilla (Green, Pink, Blue, Grey) | Vanilla (Blue, Red, Green, Black) |
| `4` | **Cobalt Ape** (Electric Blue / Cyan) | **Classic Godzilla** (Charcoal / Atomic Blue) | **Silver Werewolf** (Moonlight Silver) |
| `5` | **Yeti / Albino** (*Rampage* Film White) | **Burning Godzilla** (Obsidian / Magma) | **Blood Moon** (Deep Crimson) |
| `6` | **Mecha-Kong** (Gunmetal / Chrome) | **Reptar** (Emerald-Teal / Chartreuse) | **Jon Talbain** (Midnight Blue / Ice) |
| `7` | **Infernal Ape** (Charcoal / Magma) | **Mecha-Lizzie** (Titanium Silver) | **Dire Wolf** (Ash-Grey / Charcoal) |
| `8` | **Scarlet Ape** (Ruby-Crimson / Rose) | **Crimson Rex** (Ruby-Red / Coral) | **Amaterasu** (Arctic White / Vermilion) |

### 4. Additional Polish & Smart Defaults
- **Title Screen Branding:** Non-blinking yellow **`UNLEASHED`** subtitle added cleanly under `RAMPAGE / World Tour ™` on the Title Screen.
- **Max Volume Defaults:** SFX Volume and Music Volume default to max (`127 / 0x7F`) on fresh boot instead of the quiet vanilla defaults.
- **Stock 4 MB N64 Hardware Compatible:** Entire custom payload fits inside a 16 KB cave (`0x803F0000..0x803F3FFF`) reserved below the stock 4 MB RDRAM ceiling — **no Expansion Pak required**.

---

## Screenshots

| Title Screen (`UNLEASHED`) | Secret Level (`UNDERWORLD`) — Cobalt George + Cobalt HUD Bar |
| :---: | :---: |
| ![Title Screen](screenshots/title_screen.png) | ![Cobalt George in Underworld](screenshots/secret_level_cobalt_george.png) |

| Unleashed Options Menu | Save / Load Menu (`AUTO SAVE ENABLED`) |
| :---: | :---: |
| ![Unleashed Menu](screenshots/unleashed_menu.png) | ![Save Load Menu](screenshots/saveload_menu.png) |

| Monster Select — Cobalt Ape |
| :---: |
| ![Cobalt George](screenshots/select_cobalt_george.png) |

---

## Patching Instructions & Verified Checksums

Apply **`Rampage - World Tour Unleashed 64 v1.1.bps`** to a clean USA big-endian (`.z64`) ROM using **[Floating IPS (Flips)](https://www.romhacking.net/utilities/1040/)** or **[RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/)**.

- **Clean Source ROM**: `Rampage - World Tour (USA).z64` (No-Intro, big-endian `.z64`)
  - Size: `12,582,912` bytes (12 MB)
  - CRC32: `211119DD`
  - MD5: `4645672a0cf00ada9b5e37cfde8b024e`
  - SHA-1: `7a6c8758e67fd3da99e3420983c0d6df83e41c6b`
- **Patched Output ROM**: `Rampage - World Tour Unleashed 64.z64` (v1.1)
  - Size: `12,582,912` bytes (12 MB)
  - CRC32: `65FF9D53`
  - MD5: `cad55db47734433f879e6cb3569f1264`
  - SHA-1: `697655bf1832a33f7e815eedb2cfb92ee71ba79e`
  - N64 CIC-6102 Header CRC1 / CRC2: `4DE0F78E` / `1D2AE47F`
- **BPS Patch**: [`Rampage - World Tour Unleashed 64 v1.1.bps`](Rampage%20-%20World%20Tour%20Unleashed%2064%20v1.1.bps)
  - Size: `15,011` bytes
  - Patch CRC32: `2144DF1C` (round-trip verified)

---

## Changelog
- **v1.1:**
  - Auto-save all players' Controller Config button mappings to SRAM upon exiting Controller Config (when Auto-Save is enabled).
  - Resuming a saved game via `RESTORE GAME` now shows the City Name intro screen cleanly, resets player scores to `0`, and restores active players' health to maximum (`100%`).
  - Added **`VIEW HIGH SCORES`** (George / Lizzie / Ralph Top Five viewer) and **`RESET SCORES`** (2-press confirmed reset to vanilla Midway defaults, persisted to SRAM) to the Unleashed Options menu.
- **v1.0:** Initial release (32 KB Cartridge SRAM, zero Pak nag prompts, Unleashed menu with 134-City Select, Damage Friends, Arcade Damage Scaling, 15 custom monster palettes + matching HUD bars, boot auto-load & auto-save).

> **Emulator / Flashcart Note:** This patch sets the **N64 Advanced Homebrew Header** (`0x34..0x37 = 01 01 01 FF`, `0x3C..0x3F = 45 44 45 30`) so modern emulators (mupen64plus-next, Ares, Simple64) and flashcarts (EverDrive-64 X7, SummerCart64) automatically select **32 KB SRAM** with Rumble Pak support. If using an older emulator that ignores the homebrew header, manually set Save Type to **SRAM (32 KB)**.

---

## Credits
- **Hack, MIPS R4300i Assembly, Palettes & Tooling:** AJ Ryan (@ONLYUSEmeFEET)
- **Original Game:** Midway Games Inc. / Saffire (1997)
