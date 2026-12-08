Add-Type @"
using System;
using System.Runtime.InteropServices;
public class W2 {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
}
"@
$p = Get-Process lceda-pro -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like '74CNN-BRD*' }
foreach ($x in $p) {
  [void][W2]::ShowWindow($x.MainWindowHandle, 9)
  [void][W2]::SetForegroundWindow($x.MainWindowHandle)
  "focused $($x.Id) $($x.MainWindowTitle)"
}
