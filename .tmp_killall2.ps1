$procs = Get-CimInstance Win32_Process -Filter "Name='vsimk.exe' or Name='vsim.exe' or Name='vish.exe'"
foreach ($p in $procs) {
  & taskkill /F /T /PID $p.ProcessId 2>&1 | Out-String | Write-Output
}
Start-Sleep -Seconds 3
$left = Get-CimInstance Win32_Process -Filter "Name='vsimk.exe' or Name='vsim.exe' or Name='vish.exe'"
if ($left) { $left | ForEach-Object { Write-Output ("STILL " + $_.Name + " " + $_.ProcessId) } } else { Write-Output "ALL CLEAR" }
Write-Output ("now " + (Get-Date -Format "HH:mm:ss"))
