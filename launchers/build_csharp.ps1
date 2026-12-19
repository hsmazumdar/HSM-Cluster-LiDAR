# build_csharp.ps1 - rebuild MazCluster.exe (Release | x64, .NET Framework 4.8) from source.
# Called by 03_Build_CSharp_Release.bat. The rebuilt exe is written to
# src\MazClusterLiDAR\MazCluster\bin\Release\MazCluster.exe (same place as the prebuilt one).
. (Join-Path $PSScriptRoot '_common.ps1')
Write-Header 'Rebuild MazCluster.exe (Release x64)'
$proj = Join-Path $RepoRoot 'src\MazClusterLiDAR\MazCluster\MazCluster.csproj'

$msbuild = $null
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
if (Test-Path $vswhere) {
    $msbuild = & $vswhere -latest -products * -requires Microsoft.Component.MSBuild -find 'MSBuild\**\Bin\MSBuild.exe' | Select-Object -First 1
}
if (-not $msbuild) {
    foreach ($y in @('2022', '2019')) {
        foreach ($ed in @('Community', 'Professional', 'Enterprise', 'BuildTools')) {
            $p = "C:\Program Files\Microsoft Visual Studio\$y\$ed\MSBuild\Current\Bin\MSBuild.exe"
            if (Test-Path $p) { $msbuild = $p; break }
        }
        if ($msbuild) { break }
    }
}
if (-not $msbuild) {
    $c = Get-Command msbuild -ErrorAction SilentlyContinue
    if ($c) { $msbuild = $c.Source }
}

$before = if (Test-Path $HsmExe) { (Get-FileHash $HsmExe).Hash } else { '' }
if ($msbuild) {
    Write-Host "Using MSBuild: $msbuild"
    & $msbuild $proj /p:Configuration=Release /p:Platform=x64 /m /nologo /v:minimal | Out-Host
    $rc = $LASTEXITCODE
} else {
    $csc = 'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe'
    if (-not (Test-Path $csc)) {
        Write-Host '[FAIL] Neither MSBuild (Visual Studio 2019/2022 or Build Tools) nor .NET Framework csc.exe was found.'
        Write-Host '       Install Visual Studio 2022 Community (free) with the ".NET desktop development" workload,'
        Write-Host '       or just use the prebuilt src\MazClusterLiDAR\MazCluster\bin\Release\MazCluster.exe.'
        exit 1
    }
    Write-Host "MSBuild not found; compiling with $csc"
    $srcDir = Split-Path $proj
    $outDir = Join-Path $srcDir 'bin\Release'
    New-Item -ItemType Directory -Force $outDir | Out-Null
    $srcs = @('Cluster.cs', 'Cluster.Designer.cs', 'Node.cs', 'SparseDistanceMatrix.cs', 'LidarCli.cs', 'Program.cs',
              'Properties\AssemblyInfo.cs', 'Properties\Resources.Designer.cs', 'Properties\Settings.Designer.cs') |
              ForEach-Object { Join-Path $srcDir $_ }
    $refs = @('/r:System.dll', '/r:System.Core.dll', '/r:System.Data.dll', '/r:System.Drawing.dll',
              '/r:System.Windows.Forms.dll', '/r:System.Xml.dll', '/r:System.Deployment.dll')
    $res = @("/res:$(Join-Path $srcDir 'Cluster.resx'),MagaCuster.Cluster.resources",
             "/res:$(Join-Path $srcDir 'Properties\Resources.resx'),MagaCuster.Properties.Resources.resources")
    & $csc /nologo /target:winexe /platform:x64 /optimize+ "/out:$(Join-Path $outDir 'MazCluster.exe')" @refs @res @srcs | Out-Host
    $rc = $LASTEXITCODE
    Copy-Item (Join-Path $srcDir 'app.config') (Join-Path $outDir 'MazCluster.exe.config') -Force
}

if ($rc -ne 0 -or -not (Test-Path $HsmExe)) {
    Write-Host "[FAIL] Build failed (exit code $rc)."
    exit 1
}
$after = (Get-FileHash $HsmExe).Hash
Write-Host "[OK] Built $HsmExe ($((Get-Item $HsmExe).Length) bytes)"
if ($before -and $before -ne $after) { Write-Host '     (binary differs from the previous one, e.g. because of embedded build metadata or compiler version)' }
Write-Host 'Running a short self-check of the rebuilt exe ...'
$tmp = Join-Path ([System.IO.Path]::GetTempPath()) ("hsm_build_" + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory -Force $tmp | Out-Null
$sj = Join-Path $tmp 'summary.json'
$null = Invoke-HsmExe @('--nodes', '20000', '--clusters', '20', '--seed', '1', '--refine_iters', '0', '--summary_json', "`"$sj`"")
if (Test-Path $sj) {
    $s = Get-Content $sj -Raw | ConvertFrom-Json
    Write-Host ("     N={0} clusters={1} size_cv={2}" -f $s.N, $s.clusters, $s.size_cv)
    Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
    if ([double]$s.size_cv -eq 0.0) { Write-Host 'BUILD OK'; exit 0 }
}
Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
Write-Host '[FAIL] Rebuilt exe did not produce the expected summary.'
exit 1
