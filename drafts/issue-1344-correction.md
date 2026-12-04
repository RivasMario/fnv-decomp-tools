<!-- Draft reply for slaterain/nv-rs#1344. Not posted. Suggested new title:
     "Loading a save stops at the first NPC hair when the D3D9 driver is not ati/nv/ig (WARP): shader 0x1d is null" -->

Thanks for trying it six ways. You were right that it doesn't reproduce on a normal x64 PC, and I owe you a correction:
**the "model's name read as a pointer" part of my report was wrong.** It came from a bug in my own local logging, not
from nv-rs.

**What actually happens**

- I tried it on x64 as you asked: Windows 11 x64, Hyper-V VM over RDP, same commit (`3e510b5`) built natively. It
  stopped the same way. Both of my machines have no GPU, so the D3D9 driver is Microsoft's software renderer,
  `d3d10warp.dll`.
- The shader manager setup (`00b4f710`) sets `011f94a6` only when the driver name starts with `ati`, `nv` or `ig`
  and the card allows more than 0xff pixel shader instructions. With WARP the flag stays 0.
- `BSShaderManager::GetShader` creates shader **0x1d** only when that flag is set, so with WARP it returns 0.
- The first NPC hair (`FaceGenHairNoHat`) is the only model whose shader property's `vfn_b0` hands
  `PrepareGeometry` a replacement property (vtable `010b9910`), and that property wants shader 0x1d. So
  `pShader->vfn_50(geometry)` runs on a null shader: `read of unmapped memory at 00000000` in `00b57e30`.
  That matches the stop lines in my first runs.
- The `"Came"` / `"Face"` values in my later runs were my local `NULL SHADER` log line dereferencing the geometry's
  name one time too many. Sorry for the red herring.

Any real AMD/NVIDIA/Intel driver sets the flag, which is why it never stops for you.

**Confirmed workaround:** in `d3d9_adapter.tsv`, change the `GetAdapterIdentifier` driver name from `d3d10warp.dll`
to an Intel-style name (`igd3dum.dll`; an `nv` name also makes the game load `nvapi.dll`), and add the
`d3d9-capture device queries` lines (that path then creates query type 9). With that, the Zion Canyon save loads and plays.

**Suggestion, if it fits the project:** the original exe very likely does the same on a driver it doesn't know, so this
isn't a translation bug. But devboxes, VMs and Windows on ARM (WARP or Qualcomm drivers) will all hit it. Two options:
the capture tool, or the launcher on such a machine, could report a known vendor prefix for unknown drivers; or a null
check for the shader in `PrepareGeometry` (skip that geometry) would let the game continue with the hair unshaded.
Happy to make a PR for either if you want one.

I can still attach the saves if they're useful, but given the above you'd only see the stop with a WARP-like adapter table.

**AI disclosure:** an AI agent (Claude Code) added the logging, traced the chain and wrote this; I ran the tests.
