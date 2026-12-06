foreach ($id in 43996, 25416) {
  try {
    $p = Get-Process -Id $id -ErrorAction Stop
    Stop-Process -Id $id -Force -ErrorAction Stop
    Write-Output ("killed {0} {1}" -f $id, $p.ProcessName)
  } catch { Write-Output ("skip {0}: not running" -f $id) }
}
Start-Sleep -Seconds 2
Get-CimInstance Win32_Process -Filter "Name='vsimk.exe'" | ForEach-Object {
  Write-Output ("alive vsimk PID={0} PPID={1}" -f $_.ProcessId, $_.ParentProcessId)
}
