foreach ($id in 15520, 16856) {
  $x = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $id) -ErrorAction SilentlyContinue
  if ($x) {
    $cl = ($x.CommandLine -replace '\s+',' ')
    if ($cl.Length -gt 130) { $cl = $cl.Substring(0,130) }
    Write-Output ("PPID {0} = {1} : {2}" -f $id, $x.Name, $cl)
  } else { Write-Output ("PPID {0} gone" -f $id) }
}
