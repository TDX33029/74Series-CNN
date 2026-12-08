Add-Type @"
using System;
using System.Runtime.InteropServices;
public class Win {
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
}
"@
$p = Get-Process lceda-pro -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like '74CNN-BRD*' }
foreach ($x in $p) {
  [void][Win]::ShowWindow($x.MainWindowHandle, 9)
  [void][Win]::SetForegroundWindow($x.MainWindowHandle)
  "focused pid=$($x.Id) title=$($x.MainWindowTitle)"
}
