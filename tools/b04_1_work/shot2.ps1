Add-Type -AssemblyName System.Windows.Forms; Add-Type -AssemblyName System.Drawing
$p = Get-Process lceda-pro | Where-Object { $_.MainWindowTitle -ne '' } | Select-Object -First 1
if(-not $p){ Write-Output 'no window'; exit 1 }
Add-Type @"
using System;using System.Runtime.InteropServices;
public class W2 { [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
[DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
public struct RECT { public int Left,Top,Right,Bottom; } }
"@
[W2]::SetForegroundWindow($p.MainWindowHandle) | Out-Null
Start-Sleep -Milliseconds 800
$r = New-Object W2+RECT
[W2]::GetWindowRect($p.MainWindowHandle,[ref]$r) | Out-Null
$w = $r.Right-$r.Left; $h = $r.Bottom-$r.Top
$bmp = New-Object System.Drawing.Bitmap $w,$h
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.Left,$r.Top,0,0,$bmp.Size)
$bmp.Save('D:\Document\tempPrj\74Series-CNN\tools\b04_1_work\right_screen.png',[System.Drawing.Imaging.ImageFormat]::Png)
Write-Output "saved $w x $h"
