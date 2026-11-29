# Gojira: Kaijuu Dairantou Advance (English) — Project Context

> Single source of truth for reverse-engineered addresses, hardware rules, data cave layout, and build/test commands.

## 1. Target Platform & Toolchain
- **System**: Game Boy Advance (GBA)
- **CPU / ISA**: ARM7TDMI (32-bit ARM / 16-bit Thumb, little-endian) — **0 ASM hooks** (pure data/text/UI localization)
- **Memory Map**: ROM mapped at `0x08000000` (4 MB, no ROM expansion)
- **Display / Tile Format**: 8x8 4bpp (16-color) & 8bpp (256-color) chunky LE tiles
- **Palette Format**: 15-bit `0BGR` (`RGB555`) LE, index 0 = transparent
- **Emulator QA**: Portable `mGBA 0.10.5` (`C:\Users\onlyu\.local\mgba\mGBA-0.10.5-win64\mGBA.exe`) & `mGBA-dev` (Lua `--script` CLI)
- **Build Command**:
  ```powershell
  python gojira-advance-en/build_patch.py --src "roms/Gojira - Kaijuu Dairantou Advance (Japan).gba" --usa "roms/Godzilla - Domination! (USA).gba" --out-rom "roms/Gojira Advance (English).gba" --out-bps "gojira-advance-en/Gojira Advance (English).bps"
  ```

## 2. Clean Source ROMs
- **Base ROM (Target)**: `Gojira - Kaijuu Dairantou Advance (Japan).gba` (`AG4J`)
  - **Size**: `4,194,304` bytes (`0x400000`, stays 4 MB)
  - **CRC32**: `3157A4FC`
  - **MD5**: `f05f356facb38a1c330fa3d80ff3bd28`
  - **SHA-1**: `985599e9f65d58d67170ca9ad3eb406c6ed25217`
- **Donor Asset ROM (USA)**: `Godzilla - Domination! (USA).gba` (`AG4E`)
  - **Size**: `4,194,304` bytes (`0x400000`)
  - **CRC32**: `EADE083F`
  - **MD5**: `fb0b9d0db44ec7de4a534c2849f8b756`
  - **SHA-1**: `dfcfc6d1ad2bc629429d9ebaae0e9452efa8d0d6`

## 3. Data Cave (With Provenance)
| Range | Kind | Capacity | Provenance (How Verified Unused) | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `0x3D2D00..0x3FFFFF` | cave | `185,088 B` (`180.8 KB`) | Trailing `0x00` padding after final archive entry `0x3D2CB5` | English 493-line text table (`15,776 B`) + all 27 localized English UI sprite packs |

## 4. Key ROM Tables & Patch Sites (`AG4J`)
- **Archive Table Base**: `ROM 0x111A18` (`CPU 0x08111A18`), `391` entries (`USA`: `ROM 0x111D38`, `383` entries).
- **Language Slot-0 Text Table Pointers** (5 sites, patched from `0x08033530` → new English text table in `0x083D2D00+`):
  - `0x0036D4`, `0x006ABC`, `0x006F64`, `0x008274`, `0x00C920`
- **Battle HUD Monster Name Tile Table**: `ROM 0x0334B8..0x033517` (96 B = 6 Left strips + 6 Right strips, copied from `USA 0x0327DC..0x03283B` with Row 5 Left & Row 11 Right updated to `KIRYU` tiles `0x3E..0x40`).
- **Credits (`0x048E00..0x049A00`)**: Confirmed pure ASCII in vanilla `AG4J` (0 non-ASCII / `@` bytes).
- **Redirected Archive Entries (27 total)**:
  - **20 Direct 1-to-1 English UI Redirects (`JPN ← USA`)**: `115←128`, `214←133`, `215←131`, `219←146`, `220←93`, `221←204`, `222←48`, `223←57`, `224←122`, `225←98`, `226←56`, `227←97`, `232←129`, `233←126`, `235←198`, `238←197`, `239←137`, `241←207`, `390←364`, `391←366`.
  - **`JPN[228]` (22f Mode/Rule Pills)**: `USA[124]` (19f) + 3 English Rule Select pills (`NORMAL RULE`, `SURVIVAL RULE`, `ADRENALINE RULE`).
  - **`JPN[234]` (4f Mode/Rule Headers)**: `USA[95]` (3f) + frame 0 duplicated.
  - **`JPN[229]` (9f Big Nameplates — Monster Select, 2P VS, Winner)**: `USA[147]` with frame 3 replaced by `KIRYU™`.
  - **`JPN[240]` (19f Custom Mode Small Names)**: `USA[67]` with frame 3 replaced by `KIRYU`.
  - **`JPN[216]` (6f 3P/4P VS Nameplates)**: `USA[119]` with frame 3 replaced by `KIRYU`.
  - **`JPN[25]` (Battle HUD Tileset)**: `USA[12]` with tiles `0x3E..0x40` overwritten in-place with `KIRYU` in the vanilla 3×5 outlined HUD font.
  - **`JPN[236]` (Title Logo)**: Vanilla `JPN[236]` + 3 prepended `32×16` 8bpp OBJs imported from `assets/title_godzilla_1x.png` (`GODZILLA` subtitle in `JPN[338]`'s 256-color OBJ palette).

## 5. Confirmed Facts
- In vanilla `AG4J`, Kiryu is called `メカゴジラ` (MechaGodzilla) in the Story script and Section 44 (his ending) is identical to `AG4E`'s MechaGodzilla ending. This patch renames him `KIRYU` across all Story dialogue and UI nameplates/HUD while keeping the faithful translated ending.
- Zero references to Godzilla's green skin color exist anywhere in the 484-line USA English script.
- Fixed two repeating typos from the USA localization (`TOUCHED DOWN OH THE MOON` → `ON THE MOON`, `THE AFFECTS OF` → `THE EFFECTS OF`) plus `MECHAGODZILA` → `KIRYU` in Section 24.
- `JPN[242]` / `USA[86]` is a 6-frame explosion/smoke animation (not a nameplate) and is left untouched.
