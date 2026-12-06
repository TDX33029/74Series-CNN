foreach ($id in 37376, 47328, 2144) {
  try { Stop-Process -Id $id -Force -ErrorAction Stop; Write-Output ("killed " + $id) } catch { Write-Output ("skip " + $id) }
}
Start-Sleep -Seconds 2
Get-CimInstance Win32_Process -Filter "Name='vsimk.exe'" | ForEach-Object {
  Write-Output ("alive vsimk PID={0} PPID={1}" -f $_.ProcessId,$_.ParentProcessId)
}
