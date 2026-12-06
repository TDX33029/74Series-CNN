foreach ($id in 7916, 32424) {
  try { $p = Get-Process -Id $id -ErrorAction Stop; Stop-Process -Id $id -Force -ErrorAction Stop; Write-Output ("killed {0} {1}" -f $id,$p.ProcessName) }
  catch { Write-Output ("skip {0}" -f $id) }
}
Start-Sleep -Seconds 1
Get-CimInstance Win32_Process -Filter "Name='vsimk.exe' or Name='vsim.exe'" | ForEach-Object {
  Write-Output ("alive {0} PID={1} PPID={2}" -f $_.Name,$_.ProcessId,$_.ParentProcessId)
}
