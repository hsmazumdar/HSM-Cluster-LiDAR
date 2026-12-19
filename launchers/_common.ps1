# _common.ps1 - shared helpers for the reviewer launcher scripts.
# All paths are resolved from the repository root (the parent of this launchers/ folder).

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$HsmExe   = Join-Path $RepoRoot 'src\MazClusterLiDAR\MazCluster\bin\Release\MazCluster.exe'

function Get-PythonExe {
    foreach ($cand in @('python', 'py')) {
        $c = Get-Command $cand -ErrorAction SilentlyContinue
        if ($c) {
            try {
                $v = & $c.Source -c "import sys; print(sys.version_info[0])" 2>$null
                if ($LASTEXITCODE -eq 0 -and "$v".Trim() -eq '3') { return $c.Source }
            } catch { }
        }
    }
    return $null
}

function Invoke-Native {
    # Runs a native program, streams its output, returns its exit code.
    param([Parameter(Mandatory=$true)][string]$Exe, [string[]]$Arguments = @())
    & $Exe @Arguments | Out-Host
    return $LASTEXITCODE
}

function Invoke-HsmExe {
    # MazCluster.exe is built as a Windows (GUI-subsystem) executable, so PowerShell's '&'
    # does not wait for it and $LASTEXITCODE is not set. Start-Process -Wait handles both.
    param([Parameter(Mandatory=$true)][string[]]$Arguments)
    $p = Start-Process -FilePath $HsmExe -ArgumentList $Arguments -NoNewWindow -Wait -PassThru
    return $p.ExitCode
}

function Write-Header([string]$Text) {
    Write-Host ''
    Write-Host ('=' * 78)
    Write-Host $Text
    Write-Host ('=' * 78)
}

function Get-FreeGB([string]$Path) {
    try {
        $root = [System.IO.Path]::GetPathRoot((Resolve-Path $Path).Path)
        $d = New-Object System.IO.DriveInfo($root)
        return [math]::Round($d.AvailableFreeSpace / 1GB, 1)
    } catch { return -1 }
}
