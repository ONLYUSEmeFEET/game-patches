# Sonic Jam Reborn: Technical Internals (Sharp SM8521)

Every change in **Sonic Jam Reborn v0.2** is patched directly into the 2 MB Sharp SM8521 ROM image with zero emulator-side hooks.

## Cartridge Header & NVRAM Isolation

- **Addresses (`0x40011-0x4001C`, `0x400C0`, `0x402C9`):** Replaces `Sonic Jam` + Game ID `$0432` (`0x93`) with `SONIC REB` + `$B73F` (BIOS checksum `0x53 = ((0xB7 + 0x3F) & 0xFF) ^ 0xA5`) and updates NVRAM slot lookups to keep high scores isolated from retail saves.

## Title & Trademark Graphics

- **Addresses (`0x4899F -> 0x49F00`, `0x52097 -> 0x53F00`, `0x141000`, `0x142000`):** Encodes `39x7` `AJ RYAN` (`sy = 64`) and `67x9` outlined `REBORN` (`sy = 128`) transposed 2-bpp bitmaps in `dmbr = 0x50` (`0x140000`). Hooks `0x4899F` (`CALL 7F00h`, Bank `0x24`) and `0x52097` (`CALL 7F00h`, Bank `0x29`) to run hardware DMA (`DMC = 0x82`, `HALT 0xF1`) onto VRAM planes `DMVP = 0x00` and `0x02`.

## Physics, Camera & Input Mapping

- **Ground & Air Tuning (`0x52874`, `0x52881`, `0x4E0F9`, `0x52995`):** Ground acceleration tick mask changed from `0x07` (every 8 ticks) to `0x01` (every 2 ticks) with `+3` speed/step (`51 03 01` at `0x52881`) and initial Walk (`st 01`) base speed `5..7` (`0x4E0F9`). Midair steering (`REF`) tick mask changed from `0x0F` to `0x01`.
- **Camera Lead (`0x47C4E-0x47CA6`):** Horizontal camera deadzone shifted from `0x53-0x75` (`83-117 px`) to `0x44-0x58` (`68-88 px`), adding `+29 px` forward visibility.
- **A + B Mapping (`0x46000-0x46011`):** Consolidates jump/ability mask to `0x30` (`A | B`).

## Bidirectional Knuckles Glide (`st 21`) & Dual-Plane Sprites

- **Hooks (`0x4610E`, `0x46129`, `0x41F7D`, `0x41FEA`, `0x4D138-0x4D174`, `0x4D326`, `0x4E257`, `0x4ECEA`, `0x4FF40`, `0x45370`, `0x45375`, `0x4FF50`, `0x140000`, `0x144000`):**
  - Hooks midair fall/glide (`0x46129 -> 0x41F7D`) for Knuckles (`RE0 == 0x01`/`0x02`) when `A`/`B` is held (`REA & 0x80` via `0x4FF40`), setting facing (`REC` bit 2) and velocity (`RE1 = 0x96` left / `0x16` right). Redirects `st 07` jump-rise transitions (`0x4E257`) to `0x8275`.
  - Sets `RED = 0xBC` (Spin Attack flags) in `st 21` (`0x4ECEA`), centers Glide sprite (`xOff = 0x1D`, `yOff = 0x0A` at `0x4FF50`), widens attack X-hitbox (`0x4D138/51/67/74`) from `+/-12 px` (`0x0C`) to `+/-16 px` (`0x10`), and hooks `0x4D326 -> 0x41FEA` for midair kill bounce (`RE2 = 0`, `RE4 = 0xE8`).
  - Direction reversals (`REC ^ old_REC` bit 2) set `@02E3h = 3` (`RE7 = 1..2` at `0x4FF55..0x4FF5E`) to show the `32x23` front-facing turn sprite (`0x45375`, `sy = 196`) before resuming the `47x24` horizontal Glide sprite (`0x45370`, `sy = 0`), dual-plane encoded across `dmbr = 0x50` and `0x51`.

## Scattered Rings, Ring Audit, Elevators & Contrast

- **Scattered Rings & CPU Early-Out (`0x48314`, `0x48323-0x4833E`, `0x48534`, `0x4856F`, `0x49B40`, `0x49F30`, `0x482B8 -> 0x49B16`):** Extends scattered ring lifetime from `0x14` (`20`) to `0x3B` (`59`) ticks, syncs live coordinates (`MOVW RF2, RFC; MOVW RF4, RFE` at `0x4832F`), points collision/rendering to a 30-step multi-bounce table at `0x49B40` (`$7B40`), animates all 4 spinning ring frames (`$8E06`, `$8E56`, `$827B`, `$8E51` via `0x49F30`), and inserts a coarse `+/-64 px` early-out at `0x49B16` (`~4.4%` CPU saved over 60 frames).
- **Stage 0-11 Ring Audit & Elevator Fix (`0x4E630`, `0x4847C`, `0x52743`):** Relocates all 53 solid-embedded rings out of 1,739 total rings in Bank `0x2C` (`0x58000`) and patches `0x52743` (`JMP Z` `0x96` -> `JMP T` `0x98`) so `type = 0x01` elevators always ascend.
- **Contrast, SFX & I-Frames (`0x4A123 -> 0x4BF40`, `0x40B43 -> 0x41FB8`, `0x46151`, `0x52EC2`):** Marks player sprite draws (`@02E2h = 1`) to preserve `DMPL = 0xE4` on players while boosting other foreground objects to `DMPL = 0xF8`; NOPs (`0xFF`) the `#83h` Spin DAC burst (`0x46151-0x46155`); extends post-hit i-frames from `0x28` (`40`) to `0x4B` (`75`) ticks.

## Building from Source

```bash
python sonic-jam-reborn/tools/build_sonic_patch.py
```
