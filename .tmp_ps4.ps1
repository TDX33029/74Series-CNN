Get-CimInstance Win32_Process -Filter "Name='vsimk.exe'" | Select-Object -First 3 | ForEach-Object {
  $p = Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue
  Write-Output ("vsimk PID={0} PPID={1} CPU={2:N1}s" -f $_.ProcessId, $_.ParentProcessId, $p.CPU)
}
$f = "D:\Document\tempPrj\74Series-CNN\Simulation4\sim_smoke\sim_smoke.log"
if (Test-Path $f) {
  $fi = Get-Item $f
  Write-Output ("log lines={0} mtime={1}" -f (Get-Content $f | Measure-Object -Line).Lines, $fi.LastWriteTime.ToString("HH:mm:ss"))
}
Write-Output ("now " + (Get-Date -Format "HH:mm:ss"))
