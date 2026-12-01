param(
    [Parameter(Mandatory=$true)][string]$Item,
    [Parameter(Mandatory=$true)][string]$OutDir
)

$ErrorActionPreference = 'Stop'
$manifestPath = Join-Path $PSScriptRoot 'connector_connect_manifest.json'
$manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
$entry = $manifest | Where-Object { "$($_.board)|$($_.ref)" -eq $Item }
if (-not $entry) { throw "manifest entry not found: $Item" }

$project = $entry.project
$doc = $entry.doc
$ref = $entry.ref
$targets = $entry.pins

New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$listPath = Join-Path $OutDir "$($entry.board)_$ref`_before.json"
& easyeda sch list --project $project --doc $doc --include-pins --include-bbox > $listPath
if ($LASTEXITCODE -ne 0) { throw "sch list failed for $Item" }
$list = Get-Content -LiteralPath $listPath -Raw | ConvertFrom-Json
$comp = $list.result.components | Where-Object { $_.designator -eq $ref }
if (-not $comp) { throw "component not found: $ref" }

$results = @()
$failures = @()
foreach ($prop in $targets.PSObject.Properties) {
    $pin = $prop.Name
    $net = [string]$prop.Value
    $pinObj = $comp.pins | Where-Object { $_.pinNumber -eq $pin }
    if (-not $pinObj) { $failures += "pin $pin missing"; continue }
    $current = [string]$pinObj.net
    if ($current -eq $net) {
        $results += [ordered]@{ pin=$pin; net=$net; state='already'; }
        continue
    }
    if ($current -ne '') {
        $failures += "pin $pin already on '$current', wanted '$net'; not overwriting"
        continue
    }
    $rot = [double]$pinObj.rotation
    $dir = if ($rot -eq 180) { 'left' } elseif ($rot -eq 0) { 'right' } elseif ($rot -eq 90) { 'up' } elseif ($rot -eq 270) { 'down' } else { throw "unexpected pin rotation $rot at $ref.$pin" }
    $safe = ($pin -replace '[^0-9A-Za-z_-]','_')
    $out = Join-Path $OutDir "$($entry.board)_$ref`_$safe.json"
    $err = Join-Path $OutDir "$($entry.board)_$ref`_$safe.err"
    $ok = $false
    $lastCode = $null
    foreach ($offset in @(40, 30, 50, 60, 70)) {
        & easyeda sch connect --project $project --doc $doc --pin "$ref`:$pin" --kind net_label --net $net --direction $dir --offset $offset > $out 2> $err
        $lastCode = $LASTEXITCODE
        if ($lastCode -ne 0) { continue }
        try {
            $j = Get-Content -LiteralPath $out -Raw | ConvertFrom-Json
        } catch {
            continue
        }
        if (-not $j.ok) { continue }
        $ok = $true
        $chosenOffset = $offset
        break
    }
    if (-not $ok) {
        $failures += "pin $pin ($net) connect failed after offsets 40/30/50/60/70 (last exit=$lastCode); see $out / $err"
        break
    }
    $results += [ordered]@{ pin=$pin; net=$net; state='connected'; direction=$dir; offset=$chosenOffset; flag=$j.result.flagPrimitiveId; wire=$j.result.wirePrimitiveId; }
}

$summary = [ordered]@{
    item = $Item
    board = $entry.board
    ref = $ref
    project = $project
    doc = $doc
    total = ($targets.PSObject.Properties | Measure-Object).Count
    connected = @($results | Where-Object { $_.state -eq 'connected' }).Count
    already = @($results | Where-Object { $_.state -eq 'already' }).Count
    failures = @($failures)
    results = @($results)
}
$summaryPath = Join-Path $OutDir "$($entry.board)_$ref`_summary.json"
$summary | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $summaryPath -Encoding UTF8
if ($failures.Count -gt 0) {
    Write-Output ("FAIL " + $Item + " connected=" + $summary.connected + " already=" + $summary.already)
    $failures | ForEach-Object { Write-Output ("  " + $_) }
    exit 1
}
Write-Output ("OK " + $Item + " connected=" + $summary.connected + " already=" + $summary.already)
