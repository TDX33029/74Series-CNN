Add-Type -AssemblyName System.Windows.Forms; Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;using System.Runtime.InteropServices;
public class W2 { [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int n);
[DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
[DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
public struct RECT { public int L,T,R,B; } }
"@
$ps = Get-Process lceda-pro -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -ne '' }
foreach($p in $ps){ Write-Output ("win: " + $p.Id + " | " + $p.MainWindowTitle) }
$p = $ps | Select-Object -First 1
if(-not $p){ Write-Output "no window"; exit 1 }
[W2]::ShowWindow($p.MainWindowHandle, 9) | Out-Null   # SW_RESTORE
Start-Sleep -Milliseconds 400
[W2]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 1500
$fg = [W2]::GetForegroundWindow()
Write-Output ("foreground match: " + ($fg -eq $p.MainWindowHandle))
$r = New-Object W2+RECT
[W2]::GetWindowRect($p.MainWindowHandle, [ref]$r) | Out-Null
$w=$r.R-$r.L; $h=$r.B-$r.T
$bmp = New-Object System.Drawing.Bitmap $w,$h
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.L,$r.T,0,0,$bmp.Size)
$bmp.Save("D:\Document\tempPrj\74Series-CNN\tools\b05_2_work\final_screen2.png")
Write-Output "saved $w x $h"
