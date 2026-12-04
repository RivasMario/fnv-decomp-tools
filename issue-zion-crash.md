## `Clutter\Junk\Camera01.NIF` stops the model loader in `BSShaderManager::PrepareObject` (reads its own name as a pointer)

**Where:** Continue from `Save 50 Courier Zion Canyon` (Honest Hearts). Vanilla + all DLC, no mods (save's plugins:
FalloutNV, DeadMoney, HonestHearts, OldWorldBlues, LonesomeRoad, GunRunnersArsenal, ClassicPack, MercenaryPack,
TribalPack, CaravanPack; all installed).

**Builds:** 1.0.1 `windows-x64` release under emulation, and `main` at 3e510b5 built natively for
`aarch64-pc-windows-msvc` (`play-opt`). `NV_D3D9=real`, `NV_SOUND=out`. Every try stops; **also with
`NV_THREADS=stepped`**, so it is not a thread race.

**Stop lines** (frame varies; address 0 in the first runs, then the same text value every time):

```
Game's main stopped in frame 2130: read of unmapped memory at 00000000 (in 00b57e30 < 0043ccf0 < 00c3fc80 < 00c410b0 < 00c42da0) (in game thread 13, start 00c42da0)
Game's main stopped in frame 2358: read of unmapped memory at 656d6143 (in 00b57e30 < 0043ccf0 < 00c3fc80 < 00c410b0 < 00c42da0) (in game thread 13, start 00c42da0) (in 0044b8d0 < 00448cc0 < 00446e40 < 00c3dbf0 < 00c3dfa0 < 00456520)
```

`656d6143` is the bytes `"Came"`.

**The model:** with a local `eprintln!` in `queued_model_run_in_context` (name, file found, `BSStream` load result),
the last model before the stop is always `Clutter\Junk\Camera01.NIF` (file found, stream read: true). Its root
node is named `"Camera"`, so the bad pointer is the start of the model's own name string.

Its blocks (`Fallout - Meshes.bsa`, NIF 20.2.0.7, user 11/34):

```
0 BSFadeNode  1 BSXFlags  2 NiStringExtraData  3 bhkConvexVerticesShape  4 bhkRigidBody
5 bhkCollisionObject  6 NiTriStrips  7 BSShaderPPLightingProperty  8 BSShaderTextureSet
9 NiMaterialProperty  10 NiAlphaProperty  11 NiTriStripsData
strings: Camera, BSX, UPB, "Unyielding = 0\r\n", Camera:0
```

**Ruled out** (local logging): `Model::InitModel` hands `PrepareObject` a non-null root; `GetShader` never returned
0 before the stop. So some read below `PrepareObjectRecurse`/`PrepareGeometry` (or `UpdateProperties`) takes the
`NiFixedString` name pointer (`+8`) where it expects an object pointer, for this model only.

**AI disclosure:** an AI agent (Claude Code) added the local logging, mapped the addresses and wrote this report;
I reproduced the crash.

## x64 result (2026-12-02, x86 devbox)

Windows 11 x64 Hyper-V VM over RDP, no GPU (Hyper-V Video). Same code as the ARM run: `3e510b54` + the two PR
branches + `local/debug`, built natively for x64 (`play-opt`). Saves from Steam Cloud, **no `.nvse` co-saves present**.
Continue (Save 50, Zion Canyon) via `play/continue-repro.ps1`:

```
Game's main stopped in frame 2177: read of unmapped memory at 65636146 (in 00b57e30 < 00655fa0 < 00613c50 < 00607370 < 0043ecb0 < 00c3fc80) (in game thread 13, start 00c42da0)
```

`65636146` is the bytes `"Face"`. Same stop address, a different caller chain (`0043ecb0`, not `0043ccf0`), last
logged model `weapons\2handautomatic\127SMG.NIF`. So: **not ARM64-specific**. Still open: both boxes have no GPU
(WARP / Hyper-V), so "no hardware GPU" is not ruled out. Log: `~/dl/repro-zion.log` on the x86 box (not committed).

## ROOT CAUSE (2026-12-02, x86 devbox) — supersedes the "name read as pointer" theory above

The `"Came"` / `"Face"` addresses were **our own bug**: the `local/debug` branch's `NULL SHADER` log did
`cstr(u32(u32(geometry + 8)))`, one dereference too many, so it read the model name's first 4 bytes as an address.
With that fixed, the stop is the one the ARM box showed before the logging existed: `read of unmapped memory at 00000000`.

Real chain (step logging in `PrepareGeometry` / `GetShader`):

1. The NPC hair geometry (`FaceGenHairNoHat`) has a shader property whose `vfn_b0` returns a replacement property
   (vtable `010b9910`). It is the only model that takes that branch.
2. The replacement wants **shader 0x1d**. `GetShader(0x1d)` creates it only when byte `011f94a6` is set.
3. `011f94a6` is set in `fn_00b4f710` (shader manager setup) only when the D3D9 **driver name starts with
   `ati`, `nv` or `ig`** and the max pixel shader instruction count is above 0xff.
4. On both devboxes the driver is **`d3d10warp.dll`** (Microsoft software renderer), so the flag stays 0,
   `GetShader(0x1d)` returns null, and `pShader->vfn_50(geometry)` on that null pointer stops the game.

Why the maintainer can't reproduce: any real AMD/NVIDIA/Intel driver sets the flag.

**Workaround (verified, Zion save loads and plays):** in `d3d9_adapter.tsv` rename the driver to `igd3dum.dll`
(Intel prefix; `nv` makes the game also load `nvapi.dll`) and add the `d3d9-capture device queries` lines (the Intel
path then needs `CreateQuery 9`). Script: `play/devbox-adapter-fix.ps1`.

Possible upstream ask (Mario's call): a known-vendor fallback for unknown drivers (WARP, Qualcomm on ARM, VMs),
or a null-shader guard in `PrepareGeometry`. Original 1.4.0.525 probably behaves the same on such a driver.
