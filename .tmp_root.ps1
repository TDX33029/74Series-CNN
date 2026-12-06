$cur = Get-CimInstance Win32_Process -Filter "ProcessId=43556" -ErrorAction SilentlyContinue
$chain = @()
for ($k = 0; $k -lt 8 -and $cur; $k++) {
  $cl = $cur.CommandLine
  if ($cl -and $cl.Length -gt 100) { $cl = $cl.Substring(0,100) }
  $chain += ("{0}({1}) {2}" -f $cur.Name, $cur.ProcessId, $cl)
  $pp = $cur.ParentProcessId
  $cur = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $pp) -ErrorAction SilentlyContinue
}
$chain -join "`n  ^ "
