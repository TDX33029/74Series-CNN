foreach ($id in 33324, 34948, 23020) {
  try { Stop-Process -Id $id -Force -ErrorAction Stop; Write-Output ("killed " + $id) } catch { Write-Output ("skip " + $id) }
}
Start-Sleep -Seconds 2
Get-CimInstance Win32_Process -Filter "Name='vsimk.exe'" | ForEach-Object {
  $c = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $_.ParentProcessId) -ErrorAction SilentlyContinue
  Write-Output ("alive vsimk PID={0} parent={1}" -f $_.ProcessId, $(if($c){$c.Name}else{'?'}))
}
