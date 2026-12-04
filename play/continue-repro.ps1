param([string]$Log = "$HOME\dl\repro.log", [int]$MenuWait = 45, [string[]]$Keys = @('Down', 'Return'))
# Start nv-rs, wait for the main menu, press keys in its window (Continue), wait for the crash or a load.
Add-Type @'
using System; using System.Runtime.InteropServices;
public static class W {
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern uint MapVirtualKey(uint c, uint t);
  [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
}
'@
$vk = @{ Down = 0x28; Up = 0x26; Return = 0x0D; Escape = 0x1B }
$env:NV_D3D9 = 'real'; $env:NV_SOUND = 'out'; $env:NV_LOCAL_MODEL_LOG = '1'
$g = 'C:\Program Files (x86)\Steam\steamapps\common\Fallout New Vegas'
$p = Start-Process "$HOME\src\nv-rs\target\play-opt\nv-viewer.exe" -ArgumentList "`"$g`"" -RedirectStandardOutput "$Log.out" -RedirectStandardError $Log -PassThru
Start-Sleep $MenuWait
$p.Refresh(); $h = $p.MainWindowHandle
"window $h"
[W]::keybd_event(0x12, 0x38, 0, [UIntPtr]::Zero); [W]::keybd_event(0x12, 0x38, 2, [UIntPtr]::Zero)
[W]::SetForegroundWindow($h) | Out-Null; Start-Sleep 1
"foreground ok: $([W]::GetForegroundWindow() -eq $h)"
foreach ($k in $Keys) {
  $code = $vk[$k]; $scan = [byte][W]::MapVirtualKey($code, 0)
  $ext = if ($k -in 'Down', 'Up') { 1 } else { 0 }
  [W]::keybd_event([byte]$code, $scan, $ext, [UIntPtr]::Zero); Start-Sleep -Milliseconds 150
  [W]::keybd_event([byte]$code, $scan, ($ext -bor 2), [UIntPtr]::Zero); Start-Sleep 2
}
if ($p.WaitForExit(90000)) { "exited $($p.ExitCode)" } else { 'still running'; $p.Kill() }
