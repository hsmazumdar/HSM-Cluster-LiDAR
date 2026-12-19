# check_env.ps1 - environment check for reviewers (called by 01_Check_Environment.bat)
. (Join-Path $PSScriptRoot '_common.ps1')
$fail = 0
$warn = 0
Write-Header "HSM-Cluster LiDAR tiling - environment check"
Write-Host "Repository root : $RepoRoot"
Write-Host "Windows         : $([System.Environment]::OSVersion.VersionString)  PowerShell $($PSVersionTable.PSVersion)"
try {
    $cs = Get-CimInstance Win32_ComputerSystem
    Write-Host ("RAM             : {0:N1} GB" -f ($cs.TotalPhysicalMemory / 1GB))
} catch { }
Write-Host "Logical CPUs    : $([System.Environment]::ProcessorCount)"
Write-Host "Free disk space : $(Get-FreeGB $RepoRoot) GB"

Write-Host ''
Write-Host '--- Python ---'
$py = Get-PythonExe
if (-not $py) {
    Write-Host '[FAIL] Python 3 not found on PATH. Install Python 3.12 or 3.13 from https://www.python.org/downloads/'
    $fail++
} else {
    $ver = & $py -c "import platform; print(platform.python_version())"
    Write-Host "[OK]   Python $ver  ($py)"
    $mods = @(
        @{ m = 'numpy';      req = $true  },
        @{ m = 'scipy';      req = $true  },
        @{ m = 'sklearn';    req = $true  },
        @{ m = 'matplotlib'; req = $true  },
        @{ m = 'laspy';      req = $false },
        @{ m = 'lazrs';      req = $false },
        @{ m = 'pyproj';     req = $false }
    )
    foreach ($x in $mods) {
        $v = & $py -c "import $($x.m) as _m; print(getattr(_m, '__version__', 'installed'))" 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Host ("[OK]   {0,-11} {1}" -f $x.m, "$v".Trim())
        } elseif ($x.req) {
            Write-Host "[FAIL] $($x.m) missing (needed for smoke test and benchmarks): python -m pip install -r requirements.txt"
            $fail++
        } else {
            Write-Host "[WARN] $($x.m) missing (only needed for 04_Download_USGS_3DEP_Data): python -m pip install `"laspy[lazrs]`" pyproj"
            $warn++
        }
    }
    $tv = & $py -c "import torch; print(torch.__version__, torch.cuda.is_available(), (torch.cuda.get_device_name(0) if torch.cuda.is_available() else '-'))" 2>$null
    if ($LASTEXITCODE -eq 0) {
        $parts = "$tv".Trim() -split ' ', 3
        if ($parts[1] -eq 'True') { Write-Host "[OK]   torch       $($parts[0])  CUDA available: $($parts[2])" }
        else { Write-Host "[INFO] torch       $($parts[0])  CUDA not available (07_Run_GPU_Downstream needs an NVIDIA CUDA GPU + CUDA build of torch)" }
    } else {
        Write-Host '[INFO] torch not installed (only needed for 07_Run_GPU_Downstream)'
    }
}

Write-Host ''
Write-Host '--- HSM-Cluster binary ---'
if (Test-Path $HsmExe) {
    $len = (Get-Item $HsmExe).Length
    Write-Host "[OK]   $HsmExe ($len bytes)"
} else {
    Write-Host "[FAIL] MazCluster.exe not found. Run 03_Build_CSharp_Release.bat"
    $fail++
}

Write-Host ''
Write-Host '--- C# build tools (optional; only for 03_Build_CSharp_Release) ---'
$msbuild = $null
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
if (Test-Path $vswhere) {
    $msbuild = & $vswhere -latest -products * -requires Microsoft.Component.MSBuild -find 'MSBuild\**\Bin\MSBuild.exe' | Select-Object -First 1
}
if (-not $msbuild) {
    foreach ($ed in @('Community', 'Professional', 'Enterprise', 'BuildTools')) {
        $p = "C:\Program Files\Microsoft Visual Studio\2022\$ed\MSBuild\Current\Bin\MSBuild.exe"
        if (Test-Path $p) { $msbuild = $p; break }
    }
}
if ($msbuild) { Write-Host "[OK]   MSBuild: $msbuild" } else { Write-Host '[INFO] MSBuild not found (prebuilt MazCluster.exe can still be used)' }
$fx = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (Test-Path $fx) { Write-Host '[OK]   .NET Framework 4.x csc.exe present' } else { Write-Host '[INFO] .NET Framework 4.x csc.exe not found' }

Write-Host ''
Write-Host '--- Datasets (not stored in the repository; created by 04_Download_USGS_3DEP_Data) ---'
foreach ($d in @(@('ia_western_10m.bin', 10000110), @('sf_waterfront_11m.bin', 11601627), @('ia_western_50m.bin', 51480356))) {
    $p = Join-Path $RepoRoot "data\$($d[0])"
    if (Test-Path $p) {
        $fs = [System.IO.File]::OpenRead($p); $br = New-Object System.IO.BinaryReader($fs); $n = $br.ReadInt32(); $br.Close()
        $tag = if ($n -eq $d[1]) { 'OK' } else { 'WARN' }
        Write-Host ("[{0}]   data\{1}: N = {2:N0}" -f $tag, $d[0], $n)
    } else {
        Write-Host "[--]   data\$($d[0]) not present (optional until full reproduction)"
    }
}

Write-Host ''
Write-Host '--- Published results ---'
if ($py) {
    $rc = Invoke-Native $py @((Join-Path $RepoRoot 'tools\verify_published_results.py'))
    if ($rc -ne 0) { $fail++ }
    Write-Host ''
    Write-Host 'Multi-seed summary (results\multi_seed_summary.md):'
    Get-Content (Join-Path $RepoRoot 'results\multi_seed_summary.md') | ForEach-Object { Write-Host "  $_" }
} else {
    Write-Host '[SKIP] Python unavailable; cannot verify result tables.'
}

Write-Host ''
if ($fail -eq 0) {
    Write-Host "ENVIRONMENT CHECK PASSED ($warn warning(s)). Next: 02_Quick_Smoke_Test.bat"
    exit 0
} else {
    Write-Host "ENVIRONMENT CHECK FAILED: $fail problem(s)."
    exit 1
}
