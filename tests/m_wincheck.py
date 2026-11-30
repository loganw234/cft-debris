r"""m_wincheck.py - cft-debris DEBRIS-M: gate M2(c)'s check of the Windows-side process that holds the GPU service: it was
started through WMI (tests/m_winstart.ps1), it is not in the lead's process tree nor in the lead's job, and it runs on.
Windows only; standard library and ctypes. It reads processes and changes nothing.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-M, 2026-11-24. Its job query follows
DEBRIS-I's tests/i_lib.py (QueryInformationJobObject's process list; cft-debris's own, MIT).

usage (the lead, from the same kind of shell that ran m_winstart.ps1):
  python -I -B tests/m_wincheck.py --record <OutDir>\<Tag>.start.json [--min-minutes M] [--wait-exit S]
It writes <OutDir>\<Tag>.check.NNN.json (new) and prints one PASS or FAIL line a criterion.

CRITERIA (M2(c), fixed before any run):
 W1 the record's PID is alive and its creation time is the record's (not a reused PID);
 W2 it was created through WMI (its parent is WmiPrvSE.exe), and it is not in the lead's process tree: every ancestor
    it shares with this checker's own ancestor chain (this checker runs in the lead's shell) is a process of session 0,
    the system's (services.exe and wininit.exe root every chain); none is a process of the lead's session.
    (Restated 2026-11-24 after the first desktop test, wt1.check.001.json, failed the first wording, "shares no process",
    on services.exe and wininit.exe alone; the WMI-created process ran in the user's session 1.)
 W3 neither it nor any of its descendants is in the job this checker runs in (QueryInformationJobObject's process
    list of the calling process's job; "no job" if the checker is in none);
 W4 (with --min-minutes M) it has been alive at least M minutes;
 --wait-exit S: instead, wait up to S s for the PID to exit, and report when it did (for a restart's stop).
"""
import argparse
import ctypes
import ctypes.wintypes as w
import datetime
import hashlib
import json
import os
import sys
import time

k32 = ctypes.WinDLL("kernel32", use_last_error=True)


class PE32(ctypes.Structure):
    _fields_ = [("dwSize", w.DWORD), ("cntUsage", w.DWORD), ("th32ProcessID", w.DWORD), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", w.DWORD), ("cntThreads", w.DWORD), ("th32ParentProcessID", w.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", w.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


k32.CreateToolhelp32Snapshot.restype = w.HANDLE
k32.Process32FirstW.argtypes = [w.HANDLE, ctypes.POINTER(PE32)]
k32.Process32NextW.argtypes = [w.HANDLE, ctypes.POINTER(PE32)]
k32.OpenProcess.restype = w.HANDLE
k32.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
k32.GetProcessTimes.argtypes = [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4
k32.QueryInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD, ctypes.POINTER(w.DWORD)]
k32.IsProcessInJob.argtypes = [w.HANDLE, w.HANDLE, ctypes.POINTER(w.BOOL)]
k32.GetExitCodeProcess.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
k32.CloseHandle.argtypes = [w.HANDLE]
k32.ProcessIdToSessionId.argtypes = [w.DWORD, ctypes.POINTER(w.DWORD)]


def session_of(pid):
    sid = w.DWORD()
    return sid.value if k32.ProcessIdToSessionId(pid, ctypes.byref(sid)) else None


def snapshot():
    """{pid: (ppid, exe name)} of every process now."""
    h = k32.CreateToolhelp32Snapshot(0x2, 0)
    out = {}
    e = PE32()
    e.dwSize = ctypes.sizeof(PE32)
    ok = k32.Process32FirstW(h, ctypes.byref(e))
    while ok:
        out[e.th32ProcessID] = (e.th32ParentProcessID, e.szExeFile)
        ok = k32.Process32NextW(h, ctypes.byref(e))
    k32.CloseHandle(h)
    return out


def creation_filetime(pid):
    """The process's creation time as a FILETIME integer (100 ns since 1601, UTC), or None; and whether it still runs."""
    h = k32.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None, False
    c, e, kt, ut = w.FILETIME(), w.FILETIME(), w.FILETIME(), w.FILETIME()
    k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt), ctypes.byref(ut))
    code = w.DWORD()
    k32.GetExitCodeProcess(h, ctypes.byref(code))
    k32.CloseHandle(h)
    return (c.dwHighDateTime << 32) | c.dwLowDateTime, code.value == 259     # STILL_ACTIVE


def same_ct(ct, want):
    """Creation times at a microsecond: WMI's CreationDate (the record's) holds microseconds, GetProcessTimes 100 ns."""
    return ct is not None and want is not None and int(ct) // 10 == int(want) // 10


def chain(pid, procs):
    out, seen = [], set()
    while pid in procs and pid not in seen and pid != 0:
        seen.add(pid)
        out.append((pid, procs[pid][1]))
        pid = procs[pid][0]
    return out


def descendants(pid, procs):
    out, front = [], {pid}
    while front:
        nxt = {p for p, (pp, _n) in procs.items() if pp in front and p not in out and p != pid}
        out += sorted(nxt)
        front = nxt
    return out


def my_job_pids():
    """The PIDs of the job this process is in, or None if it is in none."""
    inj = w.BOOL()
    k32.IsProcessInJob(k32.GetCurrentProcess(), None, ctypes.byref(inj))
    if not inj.value:
        return None
    n = 4096
    buf = (ctypes.c_byte * (8 + 8 * n))()
    if not k32.QueryInformationJobObject(None, 3, buf, ctypes.sizeof(buf), None):
        return []
    count = ctypes.cast(buf, ctypes.POINTER(w.DWORD))[1]
    ids = ctypes.cast(ctypes.addressof(buf) + 8, ctypes.POINTER(ctypes.c_size_t))
    return [ids[i] for i in range(count)]


k32.GetCurrentProcess.restype = w.HANDLE


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", required=True)
    ap.add_argument("--min-minutes", type=float, default=0.0)
    ap.add_argument("--wait-exit", type=float, default=0.0)
    a = ap.parse_args()
    rec = json.load(open(a.record, encoding="utf-8-sig"))
    pid = int(rec["pid"])
    want_ct = rec.get("creation_filetime")
    res = {"record": os.path.basename(a.record), "pid": pid, "time": time.strftime("%Y-%m-%d %H:%M:%S %z"),
           "script_sha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()}
    fails = 0
    if a.wait_exit:
        t0 = time.time()
        while time.time() - t0 < a.wait_exit:
            ct, alive = creation_filetime(pid)
            if not alive or not same_ct(ct, want_ct):
                break
            time.sleep(1.0)
        ct, alive = creation_filetime(pid)
        ended = (not alive) or not same_ct(ct, want_ct)
        res["exited"] = ended
        res["waited_s"] = round(time.time() - t0, 1)
        print("%s wait-exit: pid %d %s after %.1f s" % ("PASS" if ended else "FAIL", pid, "ended" if ended else "STILL RUNS",
                                                        time.time() - t0))
        fails += 0 if ended else 1
    else:
        procs = snapshot()
        ct, alive = creation_filetime(pid)
        w1 = alive and same_ct(ct, want_ct)
        print("%s W1 pid %d alive: %s; creation time the record's: %s" % ("PASS" if w1 else "FAIL", pid, alive,
                                                                          same_ct(ct, want_ct)))
        fails += 0 if w1 else 1
        theirs = chain(pid, procs)
        mine = chain(os.getpid(), procs)
        common = set(theirs) & set(mine)
        # the lead's tree: this checker's ancestors in this checker's own session (the system's processes above them,
        # services.exe and wininit.exe, root every chain and are not the lead's; a user cannot read their session)
        my_s = session_of(os.getpid())
        lead_tree = [(p, n) for p, n in mine if session_of(p) == my_s]
        inside = [x for x in theirs if x in lead_tree]
        via_wmi = len(theirs) >= 2 and theirs[1][1].lower() == "wmiprvse.exe"
        w2 = w1 and via_wmi and not inside
        print("%s W2 its ancestors %s; the lead's tree (this checker's ancestors in its session %s) %s; of them among its "
              "ancestors: %s; created through WMI: %s; its session %s" % (
                  "PASS" if w2 else "FAIL", ["%d %s" % x for x in theirs], my_s, ["%d %s" % x for x in lead_tree],
                  inside or "none", via_wmi, session_of(pid)))
        fails += 0 if w2 else 1
        desc = descendants(pid, procs)
        job = my_job_pids()
        inside = [] if job is None else [p for p in [pid] + desc if p in job]
        w3 = w1 and not inside
        print("%s W3 it and its descendants %s: in this checker's job (%s): %s" % (
            "PASS" if w3 else "FAIL", ["%d %s" % (p, procs[p][1]) for p in desc if p in procs],
            "none" if job is None else "%d processes" % len(job), inside or "none"))
        fails += 0 if w3 else 1
        age_min = None
        if ct is not None:
            created = datetime.datetime(1601, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(microseconds=ct / 10)
            age_min = (datetime.datetime.now(datetime.timezone.utc) - created).total_seconds() / 60.0
        if a.min_minutes:
            w4 = w1 and age_min is not None and age_min >= a.min_minutes
            print("%s W4 alive %.1f minutes (at least %g)" % ("PASS" if w4 else "FAIL", age_min or -1, a.min_minutes))
            fails += 0 if w4 else 1
        res.update({"alive": alive, "creation_matches": same_ct(ct, want_ct), "ancestors": theirs, "checker_ancestors": mine,
                    "shared": sorted(common), "session": session_of(pid), "checker_session": session_of(os.getpid()),
                    "descendants": [(p, procs[p][1]) for p in desc if p in procs],
                    "in_checker_job": inside, "checker_job_size": None if job is None else len(job), "age_min": age_min})
    res["fails"] = fails
    base = a.record[:-len(".start.json")] if a.record.endswith(".start.json") else a.record
    k = 1
    while os.path.exists("%s.check.%03d.json" % (base, k)):
        k += 1
    with open("%s.check.%03d.json" % (base, k), "x", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1)
    print("m_wincheck: %s; written %s.check.%03d.json" % ("PASS" if not fails else "FAIL (%d)" % fails, os.path.basename(base), k))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
