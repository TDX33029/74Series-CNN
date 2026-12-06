Get-CimInstance Win32_Process -Filter "Name='vsimk.exe' or Name='vsim.exe' or Name='vish.exe'" | ForEach-Object {
  $pid_ = $_.ProcessId
  $ppid = $_.ParentProcessId
  $par = Get-CimInstance Win32_Process -Filter ("ProcessId=" + $ppid) -ErrorAction SilentlyContinue
  $pname = if ($par) { $par.Name } else { "GONE" }
  $cmd = ($_.CommandLine -replace '\s+',' ')
  if ($cmd.Length -gt 120) { $cmd = $cmd.Substring(0,120) }
  Write-Output ("{0} PID={1} PPID={2}({3}) {4}" -f $_.Name,$pid_,$ppid,$pname,$cmd)
}
