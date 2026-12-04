# fnv-decomp

Tools and notes for running and studying Fallout: New Vegas (Steam 1.4.0.525) on a Windows ARM64 machine
(Azure Cobalt 100, no GPU), alongside two upstream projects:

- [slaterain/nv-rs](https://github.com/slaterain/nv-rs): FNV engine rebuilt in Rust. Fork: `RivasMario/nv-rs`.
- [momusdigital/fnv_decomp](https://github.com/momusdigital/fnv_decomp): matching C++ decompilation. Fork:
  `RivasMario/fnv_decomp`.

No game files, decompiler output, Ghidra databases or model outputs are kept here: `.gitignore` excludes them, and
the scripts regenerate them from your own copy of the game.

## Upstream work

| Item | State |
|---|---|
| nv-rs [#1341](https://github.com/slaterain/nv-rs/pull/1341) | Draft PR: mouse over Remote Desktop (absolute raw input) |
| nv-rs [#1342](https://github.com/slaterain/nv-rs/pull/1342) | Draft PR: resizable, maximisable game window |
| nv-rs [#1343](https://github.com/slaterain/nv-rs/issues/1343) | Issue: Windows ARM64 release package (builds with no source changes). Maintainer (2026-12-02): no ARM64 package for now, issue left open |
| nv-rs [#1344](https://github.com/slaterain/nv-rs/issues/1344) | Issue: loading a save stops in `BSShaderManager::PrepareObject` (model name read as a pointer). Notes: `issue-zion-crash.md`. Maintainer (2026-12-02): no repro in six tries on x64 Windows; asks for the two saves (`.fos` + `.nvse`) and a test on an x64 PC |

## Playing on this machine

`play/play-fnv.cmd [stepped]` starts the native ARM64 `nv-viewer.exe` built from the fork's `local/play` branch
(main + both PRs + `local/debug` logging) with `NV_D3D9=real`, sound, and `NV_LOCAL_MODEL_LOG=1`; output goes to
`%USERPROFILE%\dl\game-latest.log`. One-time setup: the bundled `d3d9-capture`/`dsound-capture` tables in
`%LOCALAPPDATA%\nv-rs`, with `GetSystemMetrics 1000` (SM_REMOTESESSION) set to 0 so the game starts over RDP, and
`My Games\FalloutNV\FalloutPrefs.ini` = `low.ini` + `bFull Screen=0`, `iSize W/H=1600x900`, `iTexMipMapSkip=0`.

`play/continue-repro.ps1` starts the game and presses keys in its window (needs a connected desktop session).

## Ghidra pipeline (any PE)

- `ghidra_scripts/ExportDecomp.java`: headless export of every function's decompiled C, callers and callees to JSONL.
- `ghidra_scripts/ApplyNames.java`: writes names, plate comments and local variable names back (only `FUN_*`).
- `llm_rename.py`: sends exported functions to the home Ollama box and collects names.
- `run.ps1 analyze|name|apply`: the loop for `FalloutNV.exe` (needs a DRM-free exe; the Steam one is SteamStub-wrapped).

## Home AI naming benchmark

`bench_build.py` hides the real (Xbox PDB) names of fnv_decomp functions; `bench_variants.py` asks the model;
`bench_score.py` scores word overlap. `add_callers.py` adds caller names. Results (120 cases unless noted):

| Variant | Model | Useful | Exact |
|---|---|---|---|
| plain prompt (40 cases) | qwen2.5-coder:14b | 18% | 0 |
| describe, then name (40) | qwen2.5-coder:14b | 15% | 0 |
| 3 fixed examples (40) | qwen2.5-coder:14b | 25% | 0 |
| retrieved examples (same class, shared callees) | qwen3-hl | 37% | 11 |
| + 6 examples, identifier Jaccard, class vocabulary | qwen3-hl | 44% | 18 |
| + caller names | qwen3-hl | 54% | 21 |
| + caller names | qwen2.5-coder:14b | **58%** | **27** |

On fnv_decomp's remaining `FUN_` functions the model was not useful: they are almost all compiler-generated
(deleting destructors, thunks, STL instances), whose names follow from their class, not their behaviour.
`fnvdecomp_extract.py` / `fnvdecomp_apply.py` write `// src: GUESS` markers per fnv_decomp's README if ever needed.

## Other tools

- `coder.py`: hand any prompt file to the home coder model.
- `nif_types.py`: list the NIF blocks of a file inside a v104 BSA.
- `tasks/`: prompts given to the home model, with its answers kept for comparison.
