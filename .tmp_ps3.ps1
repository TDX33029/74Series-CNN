Get-CimInstance Win32_Process -Filter "Name='vsimk.exe' or Name='vsim.exe'" | ForEach-Object {
  Write-Output ("PID={0} PPID={1} NAME={2} CMD={3}" -f $_.ProcessId, $_.ParentProcessId, $_.Name, ($_.CommandLine -replace '\s+',' ').Substring(0,[Math]::Min(150,($_.CommandLine -replace '\s+',' ').Length)))
}
