# m_winstart.ps1 - cft-debris DEBRIS-M: start the GPU service's holder on the Windows side through WMI, so that it belongs
# to no shell of the lead's session and outlives a restart of the session (DEBRIS-M's plan, "The GPU service", Starting;
# decision 12(a)). It does not outlive a logoff or a restart of the desktop.
# cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-M, 2026-11-24.
#
# usage (the lead, from PowerShell; every path is a parameter):
#   powershell -NoProfile -ExecutionPolicy Bypass -File tests\m_winstart.ps1 -Tag <name> -OutDir <Windows folder>
#       -Command "<the command line to hold>"
# For the G service in WSL's cft-gpu the command is
#   C:\Windows\System32\wsl.exe -d cft-gpu -- bash <root>/in/tests/m_gpu.sh start <root> <run>
# which keeps one wsl.exe attached for the service's whole length (cft-fp256's practice, relayed 2026-11-24).
#
# What it does: Win32_Process.Create (Invoke-CimMethod) of
#   C:\Windows\System32\cmd.exe /d /s /c "<Command> 1>"<OutDir>\<Tag>.stdout.txt" 2>"<OutDir>\<Tag>.stderr.txt""
# (wsl.exe's stdout and stderr to separate files: to one file they overwrite each other), then writes
# <OutDir>\<Tag>.start.json (new; refused if it exists): the time, the created process's PID, its creation time and parent,
# the command line, and this script's own PID and parent, for tests\m_wincheck.py. It changes no setting.
param(
    [Parameter(Mandatory = $true)][string]$Tag,
    [Parameter(Mandatory = $true)][string]$OutDir,
    [Parameter(Mandatory = $true)][string]$Command,
    [string]$WorkDir = $env:SystemRoot
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $OutDir -PathType Container)) { throw "OutDir $OutDir is not a folder" }
$rec = Join-Path $OutDir "$Tag.start.json"
$out = Join-Path $OutDir "$Tag.stdout.txt"
$err = Join-Path $OutDir "$Tag.stderr.txt"
foreach ($p in @($rec, $out, $err)) { if (Test-Path -LiteralPath $p) { throw "$p exists: a new tag each time" } }
$cmdexe = Join-Path $env:SystemRoot 'System32\cmd.exe'
$line = "`"$cmdexe`" /d /s /c `"$Command 1>`"$out`" 2>`"$err`"`""
$t0 = [DateTimeOffset]::Now
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $line; CurrentDirectory = $WorkDir }
if ($r.ReturnValue -ne 0) { throw "Win32_Process.Create returned $($r.ReturnValue)" }
$procId = [int]$r.ProcessId
Start-Sleep -Milliseconds 500
$p = Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $procId"
$me = Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $PID"
$o = [ordered]@{
    tag = $Tag
    time = $t0.ToString('yyyy-MM-dd HH:mm:ss.fff zzz')
    unix = $t0.ToUnixTimeMilliseconds() / 1000.0
    pid = $procId
    creation = if ($p) { $p.CreationDate.ToString('o') } else { $null }
    creation_filetime = if ($p) { $p.CreationDate.ToFileTimeUtc() } else { $null }
    parent_pid = if ($p) { [int]$p.ParentProcessId } else { $null }
    parent_name = if ($p) { (Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $($p.ParentProcessId)").Name } else { $null }
    alive_after_500ms = [bool]$p
    command_line = $line
    starter_pid = $PID
    starter_parent_pid = [int]$me.ParentProcessId
    stdout = $out
    stderr = $err
    script = 'm_winstart.ps1'
    script_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $PSCommandPath).Hash.ToLower()
}
$json = $o | ConvertTo-Json
[System.IO.File]::WriteAllText($rec, ($json -replace "`r`n", "`n") + "`n", (New-Object System.Text.UTF8Encoding $false))
Write-Output "m_winstart: started pid $procId (parent $($o.parent_pid) $($o.parent_name)) through WMI; record $rec"
