param([int]$seconds = 60)
$prev = @{}
while ($true) {
  $rows = Get-CimInstance Win32_Process -Filter "Name='vsimk.exe'" | ForEach-Object {
    $p = Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue
    if ($p) { $p }
  }
  if (-not $rows) { Write-Output "no vsimk running"; break }
  foreach ($p in $rows) {
    $c = [double]$p.CPU
    $d = if ($prev.ContainsKey($p.Id)) { $c - $prev[$p.Id] } else { $c }
    $prev[$p.Id] = $c
    Write-Output ("{0} CPU={1:N1}s  +{2:N1}s/interval" -f $p.Id, $c, $d)
  }
  Start-Sleep -Seconds $seconds
}
