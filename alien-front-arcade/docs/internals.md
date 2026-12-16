# Alien Front (N-Gage) Technical Internals

This document covers the reverse-engineering findings, static binary lift architecture, verified hashes, hooks, network transport, N-Gage `.bps` patch format, and deterministic QA harness for **Alien Front (Nokia N-Gage Beta v0.5)**.

## 1. Canonical Input Hashes

All lifting, replay verification, and `.bps` patch generation target the single canonical prototype dump:

| File | Size (bytes) | SHA-256 |
| :--- | ---: | :--- |
| `AF.APP` | 997,296 | `1554905586fa0fde0e7b8b3fbb511d1ba17a2c0dbb05817b7cdc390e93c0993a` |
| `AFO.cfl` | 5,698,645 | `bb1471aaa290ee35e7b8b60668a1d87967a9f6aac3fa4266413d8a1f32ea6a4206` |

`AF.APP` is a Symbian OS 6.1 Series 60 ARMv4 E32 executable (`code_off = 0x7C`, `code_size = 0xEE0A4`, 482 imports across `EUSER`, `EFSRV`, `CONE`, `WS32`, `BTMANCLIENT`, `ESOCK`, `EIKCORE`, `HAL`, and `MEDIACLIENTAUDIO`).

## 2. Oracle-First Architecture

The codebase builds two executables sharing the same Symbian/X-Forge host layer (`src/host/`) and 156 verified C11 gameplay reimplementations (`src/reimpl/`):

1. **`afohost.exe` (ARMv4 Oracle & A/B Verifier):** Executes unmodified `AF.APP` ARMv4 code inside a cycle-deterministic interpreter (`src/host/arm_cpu.c`) and can verify all 156 C11 lifted functions per-call against live ARM execution (`--ab-verify`).
2. **`AlienFront_x64.exe` (Standalone Native x64 Binary):** Compiles with `AFO_NATIVE_X64=1` and links the statically lifted ARMv4-to-C11 translation units (`src/recomp_gen/recomp_00.c` through `recomp_15.c` + `recomp_table.c`, generated from `AF.APP`). Zero ARMv4 interpreter instructions execute at runtime (`insns=0`); `AF.APP` is loaded data-only for `.rodata`/`.data` constants and verified by SHA-256.

### Guest Virtual Memory Map

| Region | Guest VA | Size | Purpose |
| :--- | :--- | :--- | :--- |
| `AF.APP` Code/ROData/Data | `0x10000000` | `0x00100000` | Loaded E32 image sections |
| Guest Heap (`XFcCore` pool) | `0x20000000` | `0x02000000` (32 MB) | Native `XFcCore` memory + framebuffer (`9 MB` in `--deterministic`, `20 MB` in interactive mode) |
| Guest Stack | `0x2FF00000` | `0x00100000` (1 MB) | ARM/native call stack (`sp` starts at `0x2FFFFF00`) |
| Shim & Trap Area | `0x40000000` | `0x00080000` | Import stub SWI traps (`0x40000000`), injected restoration strings (`0x40034000`), virtual display/TLS objects |

## 3. Symbian & X-Forge Shims (`src/host/symbian_shims.c`)

- **Boot Sequence:** Calls `xfcAppPref` (`0x1000005C`), `XFcCoreInit` (`0x10091574`), N-Gage keymap init (`0x100718A0`), software GL device registration (`0x10091848`), `xfcAppInit` (`0x10000088`), and `AfoApp::onAppInit` (`0x100000CC`).
- **Software Audio Mixer:** Hooks Symbian `CMdaAudioOutputStream` to pull 8 kHz 16-bit mono PCM chunks (`256` samples) directly from X-Forge's internal mixer and push them to SDL2 audio.
- **CFL3 Archive Reader:** Reads `AFO.cfl` directly via `miniz` (`tinfl`) deflate decompression.

## 4. Restoration & Modernization Hooks (`src/host/restoration_hooks.c`)

All modernization and cut-content hooks are completely bypassed when `--deterministic` or `--replay` is active.

| Target VA | Symbol / Role | Hook Behavior |
| :--- | :--- | :--- |
| `0x1001F5F0` | `AfoResourceManager::load` | Fixes Hovercraft 3D preloader typo in `fn_10010688` (`lr == 0x1001072C`): remaps `0x0BBC` (`hovercraft.xff`) to `0x0BC1` (`hovercraft3d.xff`). |
| `0x100292B4` | Human tank ctor | Restores unused `m109a2_destroyed.xff` (`lr == 0x100011DC/0x1000148C`) and `merkava_destroyed.xff` (`lr == 0x1000123C/0x100014EC`) in place of `m1a2abrams_destroyed.xff` (`0x100E33C0`). |
| `0x10019A38` | Alien vehicle ctor | When 3D Campaign Enemies are enabled, assigns `spwalker_destroyed.xff` (`0x100E3360`) and `walker_destroyed.xff` (`0x100E3388`) to enemy wrecks. |
| `0x1001F48C` | `AfoResourceManager::registerResource` | Opt-in 3D Campaign Enemies: remaps billboard IDs `0x0BBC..0x0BBE` and `0x0BC3..0x0BC5` to full 3D vehicle `.xff` assets. |
| `0x100260DC` | `AfoSoundManager::ctor` | Expands sound array from `25` (`0x19`) to `33` (`0x21`) slots for all 8 unused voice clips (`v05you`, `v26well`, `v27ournext`, `v31the`, `v56well`, `v57our`, `v58look`, `v58say`). |
| `0x10026568` | `AfoSoundManager::play` | Lazily loads slots `0x19..0x20` via `0x100263C4`, rotates combat voices, and tracks Arcade pickup (`0x11..0x17`) and stage clear (`0x18`) events. |
| `0x10003F54` | `AfoHud::showMessage` | Exact enemy kill (`lr == 0x1000E1E4`) and player death (`lr == 0x1000E1B4`) detection from `AfoVehicle::die` (`0x1000E18C..0x1000E348`) for Arcade scoring, combos, time extensions, and cut voice rotation. |
| `0x10025E24` / `0x100247A8` | Tank / Alien Select render | Tracks selected vehicle index (`obj+0x20` / `obj+0x14`) and renders unused 3D hangar scenes (`select_tank.xff`, `select_alien.xff`, `alien_spawn.xff`) in `src/host/hangar_3d.c` using `0x03F0` `TriInfoBuffer` UV parsing. |
| `0x100160C4` / `0x10014080` | `AfoGame::startLevel` / `finishLevel` | Enforces 4-Stage Arcade level sequence (`gstate+0x04`: `3=Base -> 2=Beach -> 1=Cave -> 0=City`) and tracks 3D gameplay state. |
| `0x10033784` / `0x1002CE54` | `XFcCamera::init` / `XFcScene::render` | Preserves `AfoTerrain::buildRayTable` (`0x100190F8`) at authentic `(5,25,166,178)`, then expands `XFcCamera` to `(0, 25, fb_w, fb_h - 25)` and stretches the Sky + Mode-7 backdrop in `XFcGLSurfaceInternal` (`px_va = *(isurf+4)`) right before full-resolution 3D rendering. |
| `0x1005EC64` | `XFcGL::setStateI` | Keeps `XFCGL_CLIPPING` (`*(gl + 0x4C4)`) active during 3D gameplay when 3D Campaign Enemies or Hi-Res/Widescreen are enabled, preventing `XFcMesh::render` (`0x1002E870`) from sending protruding 3D vertices past `y >= fb_h` into unclipped rasterizer `fn_100A6774 -> fn_100D1FE0`. |

## 5. 1v1 Multiplayer Transport (`src/host/net_transport.c`)

- Replaces Symbian Bluetooth `BTMANCLIENT` / `ESOCK` RFCOMM discovery and sockets with either:
  - **UDP LAN Transport:** Broadcast beacon discovery + reliable sequenced packet delivery on configurable UDP port (default `27015`).
  - **In-Process Loopback Split-Screen:** Runs two independent `ArmCpu` + `SymbianHost` instances in a single SDL2 window (`F9` or `--splitscreen`), automatically bridging Bluetooth host/client discovery over zero-latency lockstep ring buffers.

## 6. N-Gage `.bps` Patcher (`tools/ngage_patcher.py`)

Generates and applies standard Beat (`.bps`) patches against canonical `AF.APP` and `AFO.cfl`:

- `patches/ngage/af_app_restoration.bps`: Patches the 2-byte Hovercraft 3D resource ID constant (`0x0BBC -> 0x0BC1`) in `AF.APP` (`fn_10010688`).
- `patches/ngage/afo_cfl_restoration.bps`: Repacks `AFO.cfl` using `tools/cfl3_tool.py` with verified intact CFL3 directory entries and restored model/wreck wiring.

Apply patches locally:

```powershell
mkdir build\ngage_mmc\System\Apps\AlienFront -Force
python tools/ngage_patcher.py apply assets/canonical/AF.APP patches/ngage/af_app_restoration.bps build/ngage_mmc/System/Apps/AlienFront/AF.APP
python tools/ngage_patcher.py apply assets/canonical/AFO.cfl patches/ngage/afo_cfl_restoration.bps build/ngage_mmc/System/Apps/AlienFront/AFO.cfl
```

## 7. Automated Deterministic QA Commands

Run under clean Windows `PATH` (`$env:PATH = "C:\Windows\System32;C:\Windows"`):

```powershell
# 1. Native x64 Human combat replay parity (2,950 frames, 0/0 mismatches)
.\build\AlienFront_x64.exe --headless --deterministic --replay tests/replays/mufhasa_combat.aforec

# 2. Native x64 Alien campaign replay parity (1,175 frames, 0/0 mismatches)
.\build\AlienFront_x64.exe --headless --deterministic --replay tests/replays/alien_campaign.aforec

# 3. Per-call ARMv4 vs C11 A/B verification (156 registered, 0 mismatches)
.\build\afohost.exe --headless --deterministic --ab-verify --replay tests/replays/mufhasa_combat.aforec
```
