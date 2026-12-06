Get-CimInstance Win32_Process -Filter "Name='vsimk.exe' or Name='vsim.exe' or Name='vish.exe'" | ForEach-Object {
  Write-Output ("{0} PID={1} PPID={2}" -f $_.Name, $_.ProcessId, $_.ParentProcessId)
}
Write-Output "--- parents ---"
foreach ($pp in 1896, 40336) {
  $x = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $pp) -ErrorAction SilentlyContinue
  if ($x) { Write-Output ("PPID {0} = {1}" -f $pp, $x.Name) } else { Write-Output ("PPID {0} gone" -f $pp) }
}
