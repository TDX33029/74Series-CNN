Get-CimInstance Win32_Process -Filter "Name='vsimk.exe' or Name='vsim.exe'" | ForEach-Object {
  $p = Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue
  if ($p) { Write-Output ("{0} {1} CPU={2:N1}s" -f $_.ProcessId, $_.Name, $p.CPU) }
}
Write-Output ("now " + (Get-Date -Format "HH:mm:ss"))
