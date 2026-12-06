$f = "D:\Document\tempPrj\74Series-CNN\Simulation4\sim_smoke\sim_smoke.log"
$done = $false
for ($i = 0; $i -lt 120; $i++) {
  if (Test-Path $f) {
    if (Select-String -Path $f -Pattern "End time:" -Quiet -ErrorAction SilentlyContinue) { $done = $true; break }
  }
  Start-Sleep -Seconds 30
}
$fi = Get-Item $f
$lines = (Get-Content $f | Measure-Object -Line).Lines
Write-Output ("done={0} lines={1} mtime={2} now={3}" -f $done, $lines, $fi.LastWriteTime.ToString("HH:mm:ss"), (Get-Date -Format "HH:mm:ss"))
Get-CimInstance Win32_Process -Filter "Name='vsimk.exe'" | ForEach-Object {
  Write-Output ("vsimk PID={0}" -f $_.ProcessId)
}
