# Gojira: Kaijuu Dairantou Advance – English Translation (v1.0)

An English translation patch for **Gojira: Kaijuu Dairantou Advance** (*ゴジラ 怪獣大乱闘 アドバンス*, Japan, `AG4J`) on Game Boy Advance.

## About This Translation
Released in Japan in late 2003 as a *Godzilla: Tokyo S.O.S.* tie-in – a year after the Western *Godzilla: Domination!* release – **Gojira: Kaijuu Dairantou Advance** features updated *Tokyo S.O.S.* monster sprites and palettes (charcoal Godzilla, Kiryu/Type-3 Mechagodzilla, and 2003 Mothra), Japanese-exclusive Rule Select modes (**Survival** and **Adrenaline**), and a randomized Story Mode stage order.

This patch ports the official English script and localized UI graphics from *Godzilla: Domination!* (USA) onto the Japanese ROM while preserving 100% of the Japanese version's original gameplay, sprites, palettes, and modes:

- **Full Script & UI Translation:** Translates all 493 lines of Story Mode dialogue, menus, HUD banners, stat bars, stage names, and the Japanese-exclusive Rule Select mode (`Normal Rule`, `Survival`, `Adrenaline`).
- **Kiryu Localization:** Adapts all Story Mode dialogue (including his ending), Monster Select (`KIRYU™`), Custom Mode, Pre-Battle VS screens, and Battle HUD from MechaGodzilla to **Kiryu** to match his *Tokyo S.O.S.* appearance.
- **Script Polish:** Corrects minor typos present in the original USA localization (`OH THE MOON` → `ON THE MOON`, `THE AFFECTS OF` → `THE EFFECTS OF`, `MECHAGODZILA` → `KIRYU`).
- **Preserved Japanese Title Screen:** Retains the original Japanese 3D logo and blue grid, adds a palette-matched English **GODZILLA** subtitle underneath, and translates `Press Start` and `Licensed by Nintendo` (palette-remapped to the Japanese title screen's 256-color palette).
- **Pure 4 MB, Zero-ASM Patch:** Fits entirely within the vanilla 4 MB ROM's unused trailing space (`0x3D2D00..0x3FFFFF`) with zero assembly hooks and no gameplay modifications.

> Looking for the expanded DX edition with all 12 playable fighters, Classic / Tokyo S.O.S. toggles, Nighttime Tokyo, and restored USA Bonus Stages? See [`godzilla-domination-dx/`](../godzilla-domination-dx/).

## Screenshots

| Title Screen | Main Menu | Rule Select |
| :---: | :---: | :---: |
| ![Title Screen](screenshots/01_title_screen.png) | ![Main Menu](screenshots/02_main_menu.png) | ![Rule Select](screenshots/03_rule_select.png) |

| Monster Select (`KIRYU™`) | Story Mode News (`KIRYU`) | Battle HUD (`KIRYU`) |
| :---: | :---: | :---: |
| ![Monster Select Kiryu](screenshots/04_monster_select_kiryu.png) | ![Story Mode Kiryu News](screenshots/05_story_kiryu_news.png) | ![Battle HUD Kiryu](screenshots/06_battle_kiryu_hud.png) |

## Changelog
- **v1.0:** Initial release (full 493-line English script & UI translation of `AG4J`, Kiryu localization across menus/dialogue/HUD, USA script typo fixes, preserved Japanese 3D title screen with English `GODZILLA` subtitle, pure 4 MB zero-ASM patch).

## Verified Checksums

| File | Size | CRC32 | MD5 | SHA-1 |
| :--- | ---: | :--- | :--- | :--- |
| **Target ROM** (`Gojira - Kaijuu Dairantou Advance (Japan).gba`) | `4,194,304 B` | `3157A4FC` | `F05F356FACB38A1C330FA3D80FF3BD28` | `985599E9F65D58D67170CA9AD3EB406C6ED25217` |
| **Patched ROM** (`Gojira Advance (English).gba`) | `4,194,304 B` | `19D36E69` | `87AC210CBB59ACA32E019B4297AB3A5C` | `D92E3C0599609B9F3E713314914C9D4705857E46` |
| **BPS Patch** (`Gojira Advance (English).bps`) | `120,373 B` | `2144DF1C` | – | – |

## Patching Instructions
1. Obtain a clean Japanese ROM of **Gojira - Kaijuu Dairantou Advance (Japan)** matching CRC32 `3157A4FC`.
2. Apply `Gojira Advance (English).bps` using **[Floating IPS (Flips)](https://www.romhacking.net/utilities/1040/)** or **[RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/)**.

## Building from Source
```powershell
python gojira-advance-en/build_patch.py `
  --src "roms/Gojira - Kaijuu Dairantou Advance (Japan).gba" `
  --usa "roms/Godzilla - Domination! (USA).gba" `
  --out-rom "roms/Gojira Advance (English).gba" `
  --out-bps "gojira-advance-en/Gojira Advance (English).bps"
```

## Credits
- **Translation Patch & Tooling:** AJ Ryan (@ONLYUSEmeFEET)
- **Official English Script & UI Assets:** WayForward Technologies / Infogrames (*Godzilla: Domination!*)
- **Original Game:** WayForward Technologies / MTO / Toho Co., Ltd.
