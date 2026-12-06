foreach ($id in 47236, 40872) {
  $cur = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $id) -ErrorAction SilentlyContinue
  $chain = @()
  for ($k = 0; $k -lt 5 -and $cur; $k++) {
    $chain += ("{0}({1})" -f $cur.Name, $cur.ProcessId)
    $pp = $cur.ParentProcessId
    $cur = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $pp) -ErrorAction SilentlyContinue
  }
  Write-Output ($chain -join " <- ")
}
