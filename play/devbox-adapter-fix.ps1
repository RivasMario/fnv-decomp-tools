# Make nv-rs's machine table work on a GPU-less devbox (WARP software renderer, usually over RDP).
#   .\devbox-adapter-fix.ps1 [-Tools <release app\tools folder>]
# 1. Captures d3d9_adapter.tsv (+ device queries) and dsound.tsv if missing.
# 2. RDP: GetSystemMetrics(0x1000 SM_REMOTESESSION) -> 0, else "cannot be run from remote desktop".
# 3. Driver name "d3d10warp.dll" -> "igd3dum.dll": FalloutNV only sets 011f94a6 (which makes hair shader
#    0x1d) for drivers named ati*/nv*/ig*. With WARP it stays 0, GetShader(0x1d) returns null and the
#    first NPC hair (FaceGenHairNoHat) stops the game in PrepareGeometry (issue #1344). "nv" would also
#    make the game load nvapi.dll, so Intel's "ig" is used.
param([string]$Tools = "$HOME\dl\nv-rs-release\x\nv-rs-preview-1.0.1-windows-x64\app\tools")
$ErrorActionPreference = 'Stop'
$dir = "$env:LOCALAPPDATA\nv-rs"; New-Item -ItemType Directory -Force $dir | Out-Null
$table = "$dir\d3d9_adapter.tsv"
if (-not (Test-Path $table)) {
    cmd /c "`"$Tools\d3d9-capture.exe`" > `"$table`""
    cmd /c "`"$Tools\d3d9-capture.exe`" device queries >> `"$table`""
}
if (-not (Test-Path "$dir\dsound.tsv")) { cmd /c "`"$Tools\dsound-capture.exe`" > `"$dir\dsound.tsv`"" }
$t = [IO.File]::ReadAllText($table)
if ($t -notmatch "(?m)^CreateQuery\t9\t") {
    $q = & "$Tools\d3d9-capture.exe" device queries | Where-Object { $_ -match "^\w+`t" }
    $t = $t.TrimEnd("`r", "`n") + "`n" + ($q -join "`n") + "`n"
}
$t = $t -replace "GetSystemMetrics\t1000\t1", "GetSystemMetrics`t1000`t0"
$t = [regex]::Replace($t, "(GetAdapterIdentifier\t[^\t]*\t[^\t]*\t)6433643130776172702e646c6c", '${1}6967643364756d2e646c6c0000')  # "igd3dum.dll\0\0", same length
[IO.File]::WriteAllText($table, $t)
"RDP line:    " + ([regex]::Match($t, "GetSystemMetrics\t1000\t\d").Value -replace "`t", ' ')
"driver:      " + ([regex]::Matches($t, "GetAdapterIdentifier\t[^\t]*\t[^\t]*\t(\w{22})").Groups[1].Value)
"query 9:     " + ([regex]::Match($t, "(?m)^CreateQuery\t9\t\S+").Value -replace "`t", ' ')
