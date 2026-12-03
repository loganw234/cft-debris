<#
n_winsampler.ps1 - DEBRIS-N's Windows load samplers (the lead's): the desktop's processors and the card's engines,
read beside each card run, so that each run can state the other load over its timed region (studies/DEBRIS-N-plan.md,
"Rates are measured on a quiet card and a quiet desktop").
cft-debris, MIT licence (see LICENSE at the repository root). Written by cft-debris's lead, 2026-12-01.

  powershell -NoProfile -File n_winsampler.ps1 -Mode sample -Out <absolute folder> -EndLocal 'yyyy-MM-dd HH:mm'
             [-Period 10] [-Card 'NVIDIA GeForce RTX 5060 Ti'] [-Label <text>] [-MaxSamples <n>]
  powershell -NoProfile -File n_winsampler.ps1 -Mode clock -Out <absolute folder> [-Distro cft-gpu] [-Label <text>]

Mode 'sample' reads, every -Period seconds (default 10), until -EndLocal, until -MaxSamples intervals are written, or
until a file named STOP appears in -Out (checked before each read):
  - the processors: one snapshot of every process (NtQuerySystemInformation, SystemProcessInformation: each process's
    id, image name, creation time, cycle count, and user + kernel time) and the idle threads' cycle counts
    (QueryIdleProcessorCycleTime). Every process is in the snapshot, the WSL VM's vmmemWSL and other protected
    processes included, with no handle opened;
  - the card's engines: Windows' per-process counter 'GPU Engine \ Utilization Percentage', read through .NET's
    PerformanceCounterCategory.ReadCategory(), which enumerates the instances afresh at every read (raw value: each
    process's cumulative running time on each engine of each adapter, in 100-ns units; instances
    pid_<pid>_luid_<luid>_phys_<n>_eng_<n>_engtype_<type>).
Every rate is the difference of two successive cumulative values over the interval between the two reads, so each
interval is covered whole, not sampled. A process (by id and creation time) or an engine instance absent at the previous
read counts its whole value in its first interval. A process that exits between two reads loses its last
part-interval; the machine's busy time, taken from the idle threads' cycles, still includes it.

Why cycles, and not the plan's Get-Counter call over '\Process(*)\% Processor Time' (MEASURED on this desktop,
2026-12-01, the lead's slip 13; lead.md):
  - one Get-Counter call over the plan's two counters took 18 to 23 s of wall time and 5 to 7 s of processor time,
    so it cannot sample every 10 s; the snapshot takes about 10 ms and the engines' read about 50 ms;
  - '% Processor Time' is the processes' user + kernel time, which on this host under-reports a busy thread: a
    10-second busy loop showed 4.30 s of thread time and 99.3% of the wall time in cycles; over 10 s of the
    desktop's own load the user + kernel times gave 0.57 processors busy and the idle threads' cycles 1.69
    (round DEBRIS-C measured a factor of 1.7 to 4; tests/cpurun.py counts cycles for the same reason).
  So the processor figures are cycles over the time-stamp counter's rate, the processor's nominal clock from the
  registry (HKLM\HARDWARE\DESCRIPTION\System\CentralProcessor\0, ~MHz; that the counter runs at it is BELIEVED, and
  each row's acct_ghz checks it), with the user + kernel figures, the plan's counter, beside them.
  The host runs Hyper-V's root scheduler (its boot event: scheduler type 0x4), so the WSL VM's virtual processors
  run as threads of its vmmem process, and their cycles are that process's.

Mode 'clock' reads a WSL distribution's clock (date +%s.%N %z) between two readings of Windows' UTC clock, 3 times, and
appends the readings to <Out>\clock.tsv: utc_before, vm_epoch, vm_zone, utc_after, rtt_ms, offset_ms (the
distribution's clock minus the midpoint of Windows' two readings), label. The first reading may start the distribution.

Files of mode 'sample' (UTF-8 without BOM, LF line ends; it refuses a folder that holds any of them):
  meta.json     at the start: the label, this script's SHA-256, the period, the start, the end limit, the OS, the
                logical processors, the counter rate taken, the adapters by LUID (Windows' DEVPKEY_GPU_Luid), the
                card's LUID, this process's id, the sources and the method.
  samples.tsv   one row per interval k >= 1 (the read at k = 0 is the reference). Processor figures are in logical
                processors (1.000 = one logical processor busy for the whole interval; the desktop has n_cpu):
                k; utc (the snapshot's time, ISO 8601 with ms); dt_s (between the two snapshots); gdt_s (between the
                two engine reads, by their own timestamps); late_ms (the read's start after its due time); read_ms
                (the snapshot and the engines' read, wall time);
                busy (n_cpu - the idle threads' cycles); vm (the WSL VM's processes, -VmPattern: vmmem*, its virtual processors, and vmwp, its worker); self (this
                sampler); others (busy - vm - self); busy_tick, others_tick (the same from user + kernel times, the
                plan's counter); acct_ghz (all processes' cycles, the idle threads' included, per logical processor
                per second, in GHz: near the counter rate when the accounting is whole);
                nproc, started, exited (processes in the snapshot, new since the last, gone since the last);
                top_others (the 3 largest other processes by cycles, name:pid=processors);
                card_vm, card_named, card_unnamed, card_all (on the card's adapter, the busiest engine's use in percent
                of the interval by: the VM's processes (-VmPattern); other Windows processes in the snapshot; ids not in the
                snapshot; all together); card_top (the largest single use on the card, pid:name:engtype=percent);
                card_flag (the card's engines flagged 'exit' or 'neg' in gpu.tsv this interval); card_gone (the card's
                engines whose every instance ended since the last read: their last part-interval is not counted).
  procs.tsv     k, kind, pid, name, cpus, cpus_tick. At k = 0 a 'start' row for each process; at k >= 1 a 'start' row
                for each new process, an 'exit' row for each process gone, and a 'cpu' row for each process with
                cycles in the interval (the idle threads excepted; cpus by cycles, cpus_tick by user + kernel time).
                The process list at any k follows from these rows.
  gpu.tsv       k, pid, name, luid, eng, engtype, pct, n_inst, flag: every engine of every process (pid, adapter,
                engine), on any adapter, with running time in the interval (pct = percent of the interval; name '?' = an
                id not in the snapshot). Windows lists each WSL guest process's GPU context as another instance under
                vmwp's id, numbered #1, #2 and so on, and the numbers can move as contexts come and go; so each engine's
                instances are summed before the difference is taken, n_inst is their number at this read, and flag is
                'exit' when there are fewer than at the last read (a context ended: the figure is exact if its running
                time was nil, as for a short nvidia-smi call, else a lower bound) or 'neg' when the sum fell (a context
                with running time ended; pct is set to 0, a lower bound). A context's running time vanishes with it.
  meta.end.json at the stop: the reason, the time, the last k written, the rows, the reads late by over 1 s, the
                skipped slots, the read errors, the largest read_ms, this process's cycles and wall time.
  errors.txt    one line per failed read (k, utc, message), or a failure of the whole sampler; absent if none.
#>
param(
    [ValidateSet('sample', 'clock')][string]$Mode = 'sample',
    [string]$Out = '',
    [double]$Period = 10,
    [string]$EndLocal = '',
    [string]$Card = 'NVIDIA GeForce RTX 5060 Ti',
    [string]$Distro = 'cft-gpu',
    [string]$Label = '',
    [int]$MaxSamples = 0,
    [string]$VmPattern = '^(vmmem|vmwp)'
)
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'
$IC = [Globalization.CultureInfo]::InvariantCulture
$Enc = New-Object Text.UTF8Encoding($false)
$Epoch0 = (New-Object DateTime(1970, 1, 1, 0, 0, 0, [DateTimeKind]::Utc)).Ticks

function F {
    param([string]$fmt)
    return [string]::Format($IC, $fmt, [object[]]$args)
}

function Utc([DateTime]$t) {
    return $t.ToUniversalTime().ToString("yyyy-MM-dd'T'HH:mm:ss.fff'Z'", $IC)
}

function New-Writer([string]$path, [string]$header) {
    if (Test-Path -LiteralPath $path) { throw "refusing to overwrite $path" }
    $w = New-Object IO.StreamWriter($path, $false, $Enc)
    $w.NewLine = "`n"
    $w.Write($header + "`n")
    $w.Flush()
    return $w
}

function Write-Json([string]$path, $obj) {
    $s = ($obj | ConvertTo-Json -Depth 5) -replace "`r`n", "`n"
    [IO.File]::WriteAllText($path, $s + "`n", $Enc)
}

if (-not $Out -or -not [IO.Path]::IsPathRooted($Out)) { throw '-Out must be an absolute path' }
if (-not (Test-Path -LiteralPath $Out)) { New-Item -ItemType Directory -Path $Out | Out-Null }

if ($Mode -eq 'clock') {
    $path = Join-Path $Out 'clock.tsv'
    $lines = New-Object 'Collections.Generic.List[string]'
    if (-not (Test-Path -LiteralPath $path)) { $lines.Add("utc_before`tvm_epoch`tvm_zone`tutc_after`trtt_ms`toffset_ms`tlabel") }
    $ErrorActionPreference = 'Continue'
    for ($i = 0; $i -lt 3; $i++) {
        $a = [DateTime]::UtcNow
        $o = & wsl.exe -d $Distro --exec date '+%s.%N %z'
        $rc = $LASTEXITCODE
        $b = [DateTime]::UtcNow
        $s = ((@($o) | ForEach-Object { [string]$_ }) -join ' ').Trim()
        $rtt = ($b - $a).TotalMilliseconds
        if ($rc -eq 0 -and $s -match '^(\d+\.\d+) ([+-]\d{4})$') {
            $vm = [double]::Parse($matches[1], $IC)
            $mid = (($a.Ticks - $Epoch0) + ($b.Ticks - $Epoch0)) / 2e7
            $lines.Add((F "{0}`t{1}`t{2}`t{3}`t{4:0.0}`t{5:0.0}`t{6}" (Utc $a) $matches[1] $matches[2] (Utc $b) $rtt (($vm - $mid) * 1000.0) $Label))
        } else {
            $lines.Add((F "{0}`t-`t-`t{1}`t{2:0.0}`t-`t{3} (rc {4}: {5})" (Utc $a) (Utc $b) $rtt $Label $rc $s))
        }
    }
    [IO.File]::AppendAllText($path, (($lines -join "`n") + "`n"), $Enc)
    $lines | Where-Object { $_ -notmatch '^utc_before' }
    exit 0
}

$ErrFile = Join-Path $Out 'errors.txt'
try {
    if (-not $EndLocal) { throw '-EndLocal is required in mode sample' }
    $End = [DateTime]::ParseExact($EndLocal, 'yyyy-MM-dd HH:mm', $IC)
    if ($End -le [DateTime]::Now) { throw "-EndLocal $EndLocal has passed" }
    if ($Period -lt 2) { throw '-Period must be at least 2 s' }
    $StopFile = Join-Path $Out 'STOP'
    if (Test-Path -LiteralPath $StopFile) { throw "$StopFile exists already" }
    foreach ($f in 'meta.json', 'samples.tsv', 'procs.tsv', 'gpu.tsv', 'meta.end.json', 'errors.txt') {
        if (Test-Path -LiteralPath (Join-Path $Out $f)) { throw "refusing: $f exists in $Out" }
    }
    $Ncpu = [Environment]::ProcessorCount
    $Mhz = [double](Get-ItemProperty -LiteralPath 'HKLM:\HARDWARE\DESCRIPTION\System\CentralProcessor\0').'~MHz'
    if (-not ($Mhz -gt 0)) { throw 'no ~MHz in the registry' }
    $Hz = $Mhz * 1e6

    Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class NWinSnap {
    [DllImport("ntdll.dll")] static extern int NtQuerySystemInformation(int cls, IntPtr buf, int len, out int ret);
    [DllImport("kernel32.dll")] static extern bool QueryIdleProcessorCycleTime(ref uint len, [Out] ulong[] buf);
    public sealed class P { public int Pid; public string Name; public long Create; public ulong Cycles; public long Ticks; }
    static IntPtr buf = IntPtr.Zero;
    static int size = 0;
    // SystemProcessInformation (5): SYSTEM_PROCESS_INFORMATION, x64 offsets: NextEntryOffset 0, CycleTime 24,
    // CreateTime 32, UserTime 40, KernelTime 48, ImageName 56 (Length) and 64 (Buffer), UniqueProcessId 80.
    public static List<P> Processes() {
        if (IntPtr.Size != 8) throw new Exception("64-bit process required");
        if (buf == IntPtr.Zero) { size = 4 << 20; buf = Marshal.AllocHGlobal(size); }
        int ret;
        while (true) {
            int st = NtQuerySystemInformation(5, buf, size, out ret);
            if (st == unchecked((int)0xC0000004)) {
                Marshal.FreeHGlobal(buf); size = Math.Max(size * 2, ret + (1 << 20)); buf = Marshal.AllocHGlobal(size);
                continue;
            }
            if (st != 0) throw new Exception("NtQuerySystemInformation status 0x" + st.ToString("x8"));
            break;
        }
        var l = new List<P>(1024);
        long off = 0;
        while (true) {
            IntPtr p = new IntPtr(buf.ToInt64() + off);
            int next = Marshal.ReadInt32(p, 0);
            int nlen = Marshal.ReadInt16(p, 56) & 0xffff;
            IntPtr nb = Marshal.ReadIntPtr(p, 64);
            string name = (nb == IntPtr.Zero || nlen == 0) ? "Idle" : Marshal.PtrToStringUni(nb, nlen / 2);
            if (name.EndsWith(".exe", StringComparison.OrdinalIgnoreCase)) name = name.Substring(0, name.Length - 4);
            l.Add(new P { Pid = (int)Marshal.ReadIntPtr(p, 80).ToInt64(), Name = name, Create = Marshal.ReadInt64(p, 32),
                          Cycles = (ulong)Marshal.ReadInt64(p, 24), Ticks = Marshal.ReadInt64(p, 40) + Marshal.ReadInt64(p, 48) });
            if (next == 0) break;
            off += next;
        }
        return l;
    }
    public static ulong IdleCycles() {
        int n = Environment.ProcessorCount;
        var b = new ulong[n];
        uint len = (uint)(n * 8);
        if (!QueryIdleProcessorCycleTime(ref len, b)) throw new Exception("QueryIdleProcessorCycleTime failed");
        ulong s = 0;
        foreach (var x in b) s += x;
        return s;
    }
}
'@

    # the adapters by LUID (DEVPKEY_GPU_Luid), and the card's
    $Adapters = New-Object 'Collections.Generic.List[object]'
    foreach ($d in @(Get-PnpDevice -Class Display -PresentOnly)) {
        $l = $null
        try { $l = (Get-PnpDeviceProperty -InstanceId $d.InstanceId -KeyName '{60b193cb-5276-4d0f-96fc-f173abad3ec6} 2' -ErrorAction Stop).Data } catch { $l = $null }
        if ($null -ne $l) {
            $u = [uint64]$l
            $Adapters.Add([ordered]@{ name = [string]$d.FriendlyName; luid = (F '0x{0:x8}_0x{1:x8}' ([uint64]($u -shr 32)) ([uint64]($u -band [uint64]4294967295))) })
        }
    }
    $CardLuid = $null
    foreach ($a in $Adapters) { if ($a.name -eq $Card -and $null -eq $CardLuid) { $CardLuid = $a.luid } }
    if ($null -eq $CardLuid) { throw ("no adapter named '{0}' among: {1}" -f $Card, (($Adapters | ForEach-Object { $_.name }) -join ', ')) }

    $CatG = New-Object Diagnostics.PerformanceCounterCategory('GPU Engine')
    $Sw = [Diagnostics.Stopwatch]::StartNew()

    function Read-Snap {
        $l = [NWinSnap]::Processes()
        $t = $Sw.Elapsed.TotalSeconds
        $idle = [NWinSnap]::IdleCycles()
        $h = @{}
        foreach ($x in $l) { $h[[string]$x.Pid + '/' + [string]$x.Create] = $x }
        return [pscustomobject]@{ list = $l; byKey = $h; t = $t; idle = $idle; utc = [DateTime]::UtcNow }
    }

    function Read-Gpu {
        # each engine's instances (name#1, name#2 ...) summed: [sum of the raw values, the number of instances]
        $c = $CatG.ReadCategory()['Utilization Percentage']
        $agg = @{}
        $ts = [long]0
        foreach ($x in $c.Values) {
            $base = $x.InstanceName -replace '#\d+$', ''
            $a = $agg[$base]
            if ($null -eq $a) { $agg[$base] = @([double]$x.RawValue, 1) } else { $a[0] += [double]$x.RawValue; $a[1] += 1 }
            $ts = $x.Sample.TimeStamp100nSec
        }
        return [pscustomobject]@{ agg = $agg; ts = $ts; sw = $Sw.Elapsed.Ticks }
    }

    function Parse-Gpu([string]$base) {
        $gv = $GName[$base]
        if ($null -eq $gv) {
            if ($base -match '^pid_(\d+)_luid_(0x[0-9a-fA-F]+_0x[0-9a-fA-F]+)_phys_(\d+)_eng_(\d+)_engtype_(.*)$') {
                $gv = @([int]$matches[1], $matches[2].ToLowerInvariant(), [int]$matches[4], $matches[5])
            } else {
                $gv = @(-1, '?', -1, $base)
            }
            $GName[$base] = $gv
        }
        return ,$gv
    }

    $vmAtStart = @([NWinSnap]::Processes() | Where-Object { $_.Name -match $VmPattern } | ForEach-Object { $_.Name + ':' + $_.Pid })
    $meta = [ordered]@{
        tool = 'n_winsampler.ps1'
        script_sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $PSCommandPath).Hash.ToLowerInvariant()
        label = $Label
        period_s = $Period
        start_utc = (Utc ([DateTime]::UtcNow))
        start_local = [DateTime]::Now.ToString('yyyy-MM-dd HH:mm:ss zzz', $IC)
        end_limit_local = $EndLocal
        max_samples = $MaxSamples
        os = [Environment]::OSVersion.VersionString
        powershell = $PSVersionTable.PSVersion.ToString()
        logical_processors = $Ncpu
        counter_rate_hz = $Hz
        counter_rate_source = 'HKLM\HARDWARE\DESCRIPTION\System\CentralProcessor\0 ~MHz (BELIEVED to be the time-stamp counter rate; acct_ghz checks it)'
        sampler_pid = $PID
        adapters = $Adapters
        card = $Card
        card_luid = $CardLuid
        sources = @('processors: NtQuerySystemInformation(SystemProcessInformation) each read: per process id, image name, creation time, cycle count, user + kernel time; QueryIdleProcessorCycleTime for the idle threads',
                    'engines: GPU Engine \ Utilization Percentage through PerformanceCounterCategory.ReadCategory() each read (instances enumerated afresh); raw = cumulative 100-ns running time')
        method = 'each rate = the difference of two successive cumulative values over the interval; processors = cycles / counter_rate_hz / dt_s'
        vm_pattern = $VmPattern
        vm_processes_at_start = $vmAtStart
        vm_note = 'the WSL utility VM: vmmem* holds its virtual processors (root scheduler), vmwp is its worker process, under which its GPU work through GPU-PV is listed (MEASURED 2026-12-01: WSLg 3D use on the display adapter under vmwp)'
    }
    Write-Json (Join-Path $Out 'meta.json') $meta

    $wS = New-Writer (Join-Path $Out 'samples.tsv') ("k`tutc`tdt_s`tgdt_s`tlate_ms`tread_ms`tbusy`tvm`tself`tothers`tbusy_tick`tothers_tick`tacct_ghz`tnproc`tstarted`texited`ttop_others`tcard_vm`tcard_named`tcard_unnamed`tcard_all`tcard_top`tcard_flag`tcard_gone")
    $wP = New-Writer (Join-Path $Out 'procs.tsv') ("k`tkind`tpid`tname`tcpus`tcpus_tick")
    $wG = New-Writer (Join-Path $Out 'gpu.tsv') ("k`tpid`tname`tluid`teng`tengtype`tpct`tn_inst`tflag")

    $GName = @{}
    $null = Read-Gpu
    $null = Read-Snap
    $s0 = Read-Snap
    $g0 = Read-Gpu
    $T0 = $Sw.Elapsed.TotalSeconds
    $sb = New-Object Text.StringBuilder
    foreach ($x in $s0.list) { if ($x.Pid -ne 0) { [void]$sb.Append((F "0`tstart`t{0}`t{1}`t`t`n" $x.Pid $x.Name)) } }
    $wP.Write($sb.ToString())
    $wP.Flush()

    $k = 0
    $lastK = 0
    $rows = 0
    $late = 0
    $skipped = 0
    $errs = 0
    $maxRead = 0.0
    $reason = ''
    while ($true) {
        $k++
        $due = $T0 + $k * $Period
        $now = $Sw.Elapsed.TotalSeconds
        if ($now -gt $due + $Period) {
            $skip = [int][Math]::Floor(($now - $due) / $Period)
            $skipped += $skip
            $k += $skip
            $due = $T0 + $k * $Period
        }
        $wait = $due - $Sw.Elapsed.TotalSeconds
        if ($wait -gt 0) { Start-Sleep -Milliseconds ([int][Math]::Ceiling($wait * 1000)) }
        if (Test-Path -LiteralPath $StopFile) { $reason = 'STOP file'; break }
        if ([DateTime]::Now -ge $End) { $reason = 'end limit'; break }
        if ($MaxSamples -gt 0 -and $rows -ge $MaxSamples) { $reason = 'max samples'; break }
        $r0 = $Sw.Elapsed.TotalSeconds
        $lateMs = ($r0 - $due) * 1000.0
        try {
            $s1 = Read-Snap
            $g1 = Read-Gpu
        } catch {
            $errs++
            [IO.File]::AppendAllText($ErrFile, (F "{0}`t{1}`t{2}`n" $k (Utc ([DateTime]::UtcNow)) $_.Exception.Message), $Enc)
            continue
        }
        $readMs = ($Sw.Elapsed.TotalSeconds - $r0) * 1000.0
        if ($lateMs -gt 1000) { $late++ }
        if ($readMs -gt $maxRead) { $maxRead = $readMs }

        # the processors
        $dt = $s1.t - $s0.t
        $cy = $Hz * $dt
        $names = @{}
        $vm = 0.0; $self = 0.0; $vmT = 0.0; $selfT = 0.0; $idleT = 0.0; $sumC = 0.0
        $started = 0; $exited = 0; $nproc = 0
        $t1 = $null; $t2 = $null; $t3 = $null
        $sbP = New-Object Text.StringBuilder
        foreach ($x in $s1.list) {
            $xid = $x.Pid
            $nm = $x.Name
            $names[$xid] = $nm
            $y = $s0.byKey[[string]$xid + '/' + [string]$x.Create]
            if ($null -eq $y) {
                if ($xid -ne 0) {
                    $started++
                    [void]$sbP.Append((F "{0}`tstart`t{1}`t{2}`t`t`n" $k $xid $nm))
                }
                $dc = [double]$x.Cycles
                $dtk = [double]$x.Ticks
            } else {
                $dc = [double]($x.Cycles - $y.Cycles)
                $dtk = [double]($x.Ticks - $y.Ticks)
            }
            $sumC += $dc
            if ($xid -eq 0) { $idleT = $dtk / 1e7 / $dt; continue }
            $nproc++
            if ($dc -le 0 -and $dtk -le 0) { continue }
            $c = $dc / $cy
            $ct = $dtk / 1e7 / $dt
            [void]$sbP.Append((F "{0}`tcpu`t{1}`t{2}`t{3:0.0000}`t{4:0.0000}`n" $k $xid $nm $c $ct))
            if ($xid -eq $PID) { $self += $c; $selfT += $ct }
            elseif ($nm -match $VmPattern) { $vm += $c; $vmT += $ct }
            else {
                $lab = $nm + ':' + $xid
                if ($null -eq $t1 -or $c -gt $t1[0]) { $t3 = $t2; $t2 = $t1; $t1 = @($c, $lab) }
                elseif ($null -eq $t2 -or $c -gt $t2[0]) { $t3 = $t2; $t2 = @($c, $lab) }
                elseif ($null -eq $t3 -or $c -gt $t3[0]) { $t3 = @($c, $lab) }
            }
        }
        foreach ($y in $s0.list) {
            if ($y.Pid -ne 0 -and -not $s1.byKey.ContainsKey([string]$y.Pid + '/' + [string]$y.Create)) {
                $exited++
                [void]$sbP.Append((F "{0}`texit`t{1}`t{2}`t`t`n" $k $y.Pid $y.Name))
            }
        }
        $busy = $Ncpu - [double]($s1.idle - $s0.idle) / $cy
        $others = $busy - $vm - $self
        $busyT = $Ncpu - $idleT
        $othersT = $busyT - $vmT - $selfT
        $acct = $sumC / $Ncpu / $dt / 1e9
        $tops = New-Object 'Collections.Generic.List[string]'
        foreach ($t in @($t1, $t2, $t3)) { if ($null -ne $t) { $tops.Add((F '{0}={1:0.000}' $t[1] $t[0])) } }

        # the engines
        $gdt = [double]($g1.ts - $g0.ts)
        if ($gdt -le 0) { $gdt = [double]($g1.sw - $g0.sw) }
        $eVm = @{}; $eNamed = @{}; $eUn = @{}; $eAll = @{}
        $top = $null
        $cardFlag = 0
        $cardGone = 0
        $sbG = New-Object Text.StringBuilder
        foreach ($base in $g1.agg.Keys) {
            $a1 = $g1.agg[$base]
            $a0 = $g0.agg[$base]
            $flag = ''
            if ($null -eq $a0) {
                $dv = $a1[0]
            } else {
                $dv = $a1[0] - $a0[0]
                if ($a1[1] -lt $a0[1]) { $flag = 'exit' }
                if ($dv -lt 0) { $dv = 0.0; $flag = 'neg' }
            }
            if ($dv -le 0 -and $flag -eq '') { continue }
            $gv = Parse-Gpu $base
            $pct = 100.0 * $dv / $gdt
            $gid = $gv[0]
            $nm = $names[$gid]
            if ($null -eq $nm) { $nm = '?' }
            [void]$sbG.Append((F "{0}`t{1}`t{2}`t{3}`t{4}`t{5}`t{6:0.000}`t{7}`t{8}`n" $k $gid $nm $gv[1] $gv[2] $gv[3] $pct $a1[1] $flag))
            if ($gv[1] -eq $CardLuid) {
                if ($flag -ne '') { $cardFlag++ }
                $e = $gv[2]
                if ($nm -eq '?') { $h = $eUn } elseif ($nm -match $VmPattern) { $h = $eVm } else { $h = $eNamed }
                $h[$e] = [double]$h[$e] + $pct
                $eAll[$e] = [double]$eAll[$e] + $pct
                if ($null -eq $top -or $pct -gt $top[0]) { $top = @($pct, (F '{0}:{1}:{2}' $gid $nm $gv[3])) }
            }
        }
        foreach ($base in $g0.agg.Keys) {
            if (-not $g1.agg.ContainsKey($base)) {
                $gv = Parse-Gpu $base
                if ($gv[1] -eq $CardLuid -and $g0.agg[$base][0] -gt 0) { $cardGone++ }
            }
        }
        $mx = @(0.0, 0.0, 0.0, 0.0)
        $i = 0
        foreach ($h in @($eVm, $eNamed, $eUn, $eAll)) {
            foreach ($v in $h.Values) { if ($v -gt $mx[$i]) { $mx[$i] = $v } }
            $i++
        }
        $topCard = ''
        if ($null -ne $top) { $topCard = F '{0}={1:0.000}' $top[1] $top[0] }

        $wS.Write((F "{0}`t{1}`t{2:0.000}`t{3:0.000}`t{4:0}`t{5:0}`t{6:0.000}`t{7:0.000}`t{8:0.000}`t{9:0.000}`t{10:0.000}`t{11:0.000}`t{12:0.0000}`t{13}`t{14}`t{15}`t{16}`t{17:0.00}`t{18:0.00}`t{19:0.00}`t{20:0.00}`t{21}`t{22}`t{23}`n" `
            $k (Utc $s1.utc) $dt ($gdt / 1e7) $lateMs $readMs $busy $vm $self $others $busyT $othersT $acct $nproc $started $exited ($tops -join ';') `
            $mx[0] $mx[1] $mx[2] $mx[3] $topCard $cardFlag $cardGone))
        $wP.Write($sbP.ToString())
        $wG.Write($sbG.ToString())
        $wS.Flush(); $wP.Flush(); $wG.Flush()
        $rows++
        $lastK = $k
        $s0 = $s1
        $g0 = $g1
    }
    $wS.Close(); $wP.Close(); $wG.Close()
    $mine = $null
    foreach ($x in [NWinSnap]::Processes()) { if ($x.Pid -eq $PID) { $mine = $x } }
    $endMeta = [ordered]@{
        stop_reason = $reason
        stop_utc = (Utc ([DateTime]::UtcNow))
        stop_local = [DateTime]::Now.ToString('yyyy-MM-dd HH:mm:ss zzz', $IC)
        last_k = $lastK
        rows = $rows
        late_over_1s = $late
        skipped_slots = $skipped
        read_errors = $errs
        max_read_ms = [Math]::Round($maxRead, 1)
        sampler_cycles_s = $(if ($null -ne $mine) { [Math]::Round([double]$mine.Cycles / $Hz, 3) } else { $null })
        sampler_tick_s = $(if ($null -ne $mine) { [Math]::Round([double]$mine.Ticks / 1e7, 3) } else { $null })
        wall_s = [Math]::Round($Sw.Elapsed.TotalSeconds, 3)
    }
    Write-Json (Join-Path $Out 'meta.end.json') $endMeta
    exit 0
} catch {
    [IO.File]::AppendAllText($ErrFile, (F "FATAL`t{0}`t{1} (line {2})`n" (Utc ([DateTime]::UtcNow)) $_.Exception.Message $_.InvocationInfo.ScriptLineNumber), $Enc)
    exit 1
}
