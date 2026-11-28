Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class WinRestore {
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y, int cx, int cy, uint flags);
  [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
}
"@
$p = Get-Process lceda-pro -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
if ($p) {
  $h = $p.MainWindowHandle
  Write-Output ("hwnd=" + $h + " iconic=" + [WinRestore]::IsIconic($h))
  [WinRestore]::ShowWindow($h, 9) | Out-Null
  Start-Sleep -Milliseconds 900
  [WinRestore]::SetWindowPos($h, [IntPtr]::Zero, 100, 60, 1600, 950, 0x0010) | Out-Null
  Start-Sleep -Milliseconds 700
  Write-Output ("restored iconic=" + [WinRestore]::IsIconic($h))
} else {
  Write-Output "no main window handle"
}
