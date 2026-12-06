Get-CimInstance Win32_Process -Filter "Name='vsimk.exe' or Name='vsim.exe' or Name='vish.exe'" | ForEach-Object {
  Write-Output ("killing {0} PID={1} PPID={2}" -f $_.Name,$_.ProcessId,$_.ParentProcessId)
  try { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue } catch {}
}
Start-Sleep -Seconds 2
$left = Get-CimInstance Win32_Process -Filter "Name='vsimk.exe' or Name='vsim.exe' or Name='vish.exe'"
if ($left) { $left | ForEach-Object { Write-Output ("still alive " + $_.Name) } } else { Write-Output "all clear" }
