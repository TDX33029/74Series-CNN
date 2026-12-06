$ids = @(11416)
foreach ($id in $ids) {
  $p = Get-Process -Id $id -ErrorAction SilentlyContinue
  if ($p) {
    try { $p.Kill(); Write-Output ("Kill() sent to {0}" -f $id) } catch { Write-Output ("Kill failed: " + $_.Exception.Message) }
  }
}
Start-Sleep -Seconds 3
$left = Get-CimInstance Win32_Process -Filter "Name='vsimk.exe' or Name='vsim.exe' or Name='vish.exe'"
if ($left) { $left | ForEach-Object { Write-Output ("STILL " + $_.Name + " " + $_.ProcessId) } } else { Write-Output "ALL CLEAR" }
