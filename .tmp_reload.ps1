Add-Type @"
using System;
using System.Runtime.InteropServices;
public class W2 {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
}
"@
Add-Type -AssemblyName System.Windows.Forms
$p = Get-Process lceda-pro | Where-Object { $_.MainWindowTitle -ne '' } | Select-Object -First 1
if (-not $p) { Write-Output "NO_WINDOW"; exit 1 }
[W2]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 700
Write-Output ("fg=" + [W2]::GetForegroundWindow() + " target=" + $p.MainWindowHandle)
[System.Windows.Forms.SendKeys]::SendWait("^r")
Write-Output "sent ^r"
