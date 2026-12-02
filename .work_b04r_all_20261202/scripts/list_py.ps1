Get-CimInstance Win32_Process -Filter "Name='python.exe'" | ForEach-Object { if ($_.CommandLine -like '*router_v1*') { Write-Output ($_.ProcessId.ToString() + ' | ' + $_.CommandLine) } }
