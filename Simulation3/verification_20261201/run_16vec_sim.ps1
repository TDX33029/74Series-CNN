param(
    [string]$Root = 'D:\Document\tempPrj\74Series-CNN',
    [string]$WorkLib = 'work_audit',
    [switch]$CompileOnly
)

$ErrorActionPreference = 'Stop'
$MS = 'C:\intelFPGA\18.0\modelsim_ase\win32aloem'
$Rtl = Join-Path $Root 'Simulation3\sim_current\rtl_eda'
$Wbase = ((Join-Path $Root 'weights\x28s') -replace '\\', '/') + '/'

if (-not (Test-Path -LiteralPath (Join-Path $MS 'vsim.exe'))) {
    throw "ModelSim not found: $MS\vsim.exe"
}
if (-not (Test-Path -LiteralPath (Join-Path $Rtl 'cnn74_top_eda.v'))) {
    throw "DUT not found: $Rtl\cnn74_top_eda.v"
}
if (-not (Test-Path -LiteralPath (Join-Path $Wbase 'vectors\img_0.hex'))) {
    throw "Weights/vectors not found: $Wbase"
}

Push-Location $Rtl
try {
    if (Test-Path -LiteralPath (Join-Path $Rtl $WorkLib)) {
        Remove-Item -LiteralPath (Join-Path $Rtl $WorkLib) -Recurse -Force
    }

    & (Join-Path $MS 'vlib.exe') $WorkLib | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'vlib failed' }
    & (Join-Path $MS 'vmap.exe') $WorkLib $WorkLib | Out-Host
    if ($LASTEXITCODE -ne 0) { throw 'vmap failed' }

    & (Join-Path $MS 'vlog.exe') -sv -work $WorkLib models_eda.v cnn74_top_eda.v tb_numeric_current.v 2>&1 |
        Tee-Object -FilePath (Join-Path $Rtl 'review_vlog.log')
    if ($LASTEXITCODE -ne 0) { throw 'vlog failed' }

    if ($CompileOnly) {
        Write-Host 'COMPILE ONLY: PASS'
        return
    }

    $segments = @(
        @{ Name = 'v0_7';   First = 0;  Count = 8 },
        @{ Name = 'v8_11';  First = 8;  Count = 4 },
        @{ Name = 'v12_15'; First = 12; Count = 4 }
    )

    foreach ($s in $segments) {
        $log = Join-Path $Rtl ("review_sim_{0}.log" -f $s.Name)
        Write-Host ("RUN vectors {0}..{1} -> {2}" -f $s.First, ($s.First + $s.Count - 1), $log)
        & (Join-Path $MS 'vsim.exe') -c -work $WorkLib tb_numeric `
            -do 'run -all; quit' `
            ("+vfirst={0}" -f $s.First) `
            ("+nvec={0}" -f $s.Count) `
            ("+wbase={0}" -f $Wbase) 2>&1 |
            Tee-Object -FilePath $log

        $text = Get-Content -LiteralPath $log -Raw
        if ($text -notmatch 'TB RESULT: PASS') {
            throw "Segment $($s.Name) did not report TB RESULT: PASS"
        }
        if ($text -notmatch 'Errors: 0') {
            throw "Segment $($s.Name) did not report Errors: 0"
        }
        for ($v = $s.First; $v -lt $s.First + $s.Count; $v++) {
            if ($text -notmatch ("VECTOR {0}: PASS" -f $v)) {
                throw "Segment $($s.Name) missing VECTOR $v PASS"
            }
        }
    }

    Write-Host 'ALL 16 VECTORS: PASS'
}
finally {
    Pop-Location
}
