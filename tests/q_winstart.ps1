# q_winstart.ps1 - cft-debris DEBRIS-Q: start the service's holder on the Windows side through WMI, as DEBRIS-M's
# tests\m_winstart.ps1 does (that file stays unchanged), but with its console window HIDDEN: Win32_ProcessStartup's
# ShowWindow = 0 (SW_HIDE) is passed to Win32_Process.Create, so there is no window whose closing would kill the service
# (DEBRIS-Q phase 2, the lead's note 5: m_winstart.ps1's starts opened visible consoles). -Show passes 1 (SW_SHOWNORMAL)
# instead: the control. The service is stopped as before, by its own stop command or STOP file, never by a window.
# cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-17.
#
# usage (the lead, from PowerShell; every path is a parameter):
#   powershell -NoProfile -ExecutionPolicy Bypass -File tests\q_winstart.ps1 -Tag <name> -OutDir <Windows folder>
#       -Command "<the command line to hold>" [-Show] [-DryRun]
# For the service in WSL's cft-gpu the command is m_winstart.ps1's:
#   C:\Windows\System32\wsl.exe -d cft-gpu -- bash <root>/in/tests/q_gpu.sh svc <root> start <run>
#
# What it does: as m_winstart.ps1 (Win32_Process.Create of cmd.exe /d /s /c "<Command> 1>out 2>err"; the record
# <OutDir>\<Tag>.start.json, new), plus:
#   - ProcessStartupInformation: a client-only Win32_ProcessStartup with ShowWindow 0 (hidden) or 1 (-Show);
#   - a read-only look at the desktop's windows before the start and 2 s after it (EnumWindows, IsWindowVisible,
#     GetClassName, GetWindowThreadProcessId; no title is read or written), recorded as counts: visible top-level
#     windows of the console classes (ConsoleWindowClass, the classic console; CASCADIA_HOSTING_WINDOW_CLASS, Windows
#     Terminal) before and after, the new ones among them, and any new visible window owned by the started process's
#     own tree; and the console hosts and terminals (conhost, OpenConsole, WindowsTerminal) created since the start;
#   - -DryRun: builds the command line and the startup object, takes the window look once, prints both, and starts
#     nothing and writes nothing.
# It changes no setting. Whether a hidden start stays hidden when Windows Terminal is the default terminal is the
# control's question (BELIEVED either way until the control runs): run -Show and the hidden start side by side.
param(
    [Parameter(Mandatory = $true)][string]$Tag,
    [Parameter(Mandatory = $true)][string]$OutDir,
    [Parameter(Mandatory = $true)][string]$Command,
    [string]$WorkDir = $env:SystemRoot,
    [switch]$Show,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public static class QWinLook {
    delegate bool EnumProc(IntPtr h, IntPtr l);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    // every visible top-level window as "handle|class|pid" (no title)
    public static string[] Visible() {
        var o = new List<string>();
        EnumWindows((h, l) => {
            if (IsWindowVisible(h)) {
                var s = new StringBuilder(256);
                GetClassName(h, s, 256);
                uint p;
                GetWindowThreadProcessId(h, out p);
                o.Add(h.ToInt64().ToString() + "|" + s.ToString() + "|" + p.ToString());
            }
            return true;
        }, IntPtr.Zero);
        return o.ToArray();
    }
}
'@
$consoleClasses = @('ConsoleWindowClass', 'CASCADIA_HOSTING_WINDOW_CLASS')
function Get-QConsoleWindows([string[]]$all) {
    @($all | Where-Object { $consoleClasses -contains ($_ -split '\|')[1] })
}
function Get-QTree([int]$root) {
    $ps = Get-CimInstance -ClassName Win32_Process
    $kids = @{}
    foreach ($p in $ps) { $k = [int]$p.ParentProcessId; if (-not $kids.ContainsKey($k)) { $kids[$k] = @() }; $kids[$k] += [int]$p.ProcessId }
    $seen = @{}; $todo = New-Object System.Collections.Queue; $todo.Enqueue($root)
    while ($todo.Count -gt 0) {
        $x = $todo.Dequeue()
        if ($seen.ContainsKey($x)) { continue }
        $seen[$x] = $true
        if ($kids.ContainsKey($x)) { foreach ($c in $kids[$x]) { $todo.Enqueue($c) } }
    }
    @($seen.Keys)
}

if (-not (Test-Path -LiteralPath $OutDir -PathType Container)) { throw "OutDir $OutDir is not a folder" }
$rec = Join-Path $OutDir "$Tag.start.json"
$out = Join-Path $OutDir "$Tag.stdout.txt"
$err = Join-Path $OutDir "$Tag.stderr.txt"
$sw = if ($Show) { 1 } else { 0 }
$cmdexe = Join-Path $env:SystemRoot 'System32\cmd.exe'
$line = "`"$cmdexe`" /d /s /c `"$Command 1>`"$out`" 2>`"$err`"`""
$si = New-CimInstance -CimClass (Get-CimClass -ClassName Win32_ProcessStartup) -Property @{ ShowWindow = [uint16]$sw } -ClientOnly
$before = [QWinLook]::Visible()
$cb = Get-QConsoleWindows $before
if ($DryRun) {
    Write-Output "q_winstart DRY RUN (nothing started, nothing written)"
    Write-Output "  command line: $line"
    Write-Output "  ProcessStartupInformation: Win32_ProcessStartup ShowWindow $($si.ShowWindow) ($(if ($Show) { 'SW_SHOWNORMAL, -Show' } else { 'SW_HIDE' }))"
    Write-Output "  the window look: $($before.Count) visible top-level windows, $($cb.Count) of the console classes ($(($consoleClasses | ForEach-Object { $c = $_; "$c $(@($cb | Where-Object { ($_ -split '\|')[1] -eq $c }).Count)" }) -join ', '))"
    Write-Output "  the record would be $rec (refused if it exists: $(Test-Path -LiteralPath $rec))"
    exit 0
}
foreach ($p in @($rec, $out, $err)) { if (Test-Path -LiteralPath $p) { throw "$p exists: a new tag each time" } }
$t0 = [DateTimeOffset]::Now
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $line; CurrentDirectory = $WorkDir; ProcessStartupInformation = $si }
if ($r.ReturnValue -ne 0) { throw "Win32_Process.Create returned $($r.ReturnValue)" }
$procId = [int]$r.ProcessId
Start-Sleep -Milliseconds 500
$p = Get-CimInstance -ClassName Win32_Process -Filter "ProcessId = $procId"
Start-Sleep -Milliseconds 1500
$after = [QWinLook]::Visible()
$ca = Get-QConsoleWindows $after
$newAll = @($after | Where-Object { $before -notcontains $_ })
$newConsole = @($ca | Where-Object { $cb -notcontains $_ })
$tree = Get-QTree $procId
$newTree = @($newAll | Where-Object { $tree -contains [int](($_ -split '\|')[2]) })
$hosts = @(Get-CimInstance -ClassName Win32_Process | Where-Object { @('conhost.exe', 'OpenConsole.exe', 'WindowsTerminal.exe') -contains $_.Name -and $_.CreationDate -ge $t0.LocalDateTime } | ForEach-Object { "$($_.Name) $($_.ProcessId) parent $($_.ParentProcessId) $(if ($tree -contains [int]$_.ProcessId) { 'in the tree' } else { 'outside the tree' })" })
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
    show_window = $sw
    console_windows_before = $cb.Count
    console_windows_after_2s = $ca.Count
    new_console_windows = $newConsole.Count
    new_visible_windows_of_the_tree = $newTree.Count
    new_visible_windows_any = $newAll.Count
    new_console_windows_classes = @($newConsole | ForEach-Object { ($_ -split '\|')[1] })
    tree_pids_at_2s = @($tree)
    hosts_created_since_start = $hosts
    command_line = $line
    starter_pid = $PID
    starter_parent_pid = [int]$me.ParentProcessId
    stdout = $out
    stderr = $err
    script = 'q_winstart.ps1'
    script_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $PSCommandPath).Hash.ToLower()
}
$json = $o | ConvertTo-Json
[System.IO.File]::WriteAllText($rec, ($json -replace "`r`n", "`n") + "`n", (New-Object System.Text.UTF8Encoding $false))
Write-Output "q_winstart: started pid $procId (parent $($o.parent_pid) $($o.parent_name)) through WMI, ShowWindow $sw; new console windows $($newConsole.Count), new visible windows of its tree $($newTree.Count), console hosts created $($hosts.Count); record $rec"
