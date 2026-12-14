# Castlevania: Symphony of the Night Reborn: Technical Internals

This document covers Sharp SM8521 hardware patches, NVRAM save IDs, object-slot allocation, and physics tweaks for `castlevania-sotn-reborn` (v0.2). Also see [`docs/cv_findings.md`](cv_findings.md).

## NVRAM & Password Architecture

- **Isolated Cartridge Header & NVRAM IDs:** Uses header title `CV REBORN` and NVRAM Game IDs `$B745` (title/completion slot) and `$B746` (binary inventory/progress slot), keeping saves isolated from the original prototype (`$0448` / `$0449`).
- **Deterministic Passwords & Slot Guard:** Replaces the random password generator with a deterministic state-based generator, writes an initialized-slot marker (`0x2A`), and guards Slot 1 loads against uninitialized `0xFFFF` headers.

## Gameplay & Room Patch Details

- **Smart Object Slot Allocator:** Room loading reclaims collected/despawned (`0xFF`) slots before overwriting active slots, preventing pickup hangs. Item tables are reordered in 14 rooms so unique relics spawn before candles and hearts.
- **Physics & Transformations:** Removes 4-frame walk startup freeze; increases midair/falling horizontal steering (`+4` to `+5` px/step across `Act 07-0A`) when Left/Right is held; balances Bat and Mist MP drain to 1 MP every 6th frame; extends Mist base duration to 80 frames.
- **Spells & Bosses:** Widens spell input buffer from 45 to 70 frames with cardinal D-Pad motions; sets Richter Belmont HP to `800` (replacing `65,535`) with a proper defeat handler; sets Stopwatch duration to 120 frames; adds Dracula intro cutscene guard against the Bat Familiar.
- **Presentation:** Adds a shadowed `Reborn` subtitle on the Title Screen and `AJ Ryan` credit on the pre-title trademark screen while preserving authentic intro crawl timing.

## Building from Source

```bash
python castlevania-sotn-reborn/tools/build_reborn_patch.py
```
