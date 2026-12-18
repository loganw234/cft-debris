"""q_below.py - cft-debris DEBRIS-Q: run one command at below-normal priority on the desktop (Windows), its children
inheriting the class, and return its exit code. On Linux it runs the command at nice 10.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-14.

usage: python -I -B tests/q_below.py -- <command> [args ...]
"""
import os
import subprocess
import sys


def below():
    """This process to below-normal priority (Windows: BELOW_NORMAL_PRIORITY_CLASS, which the children it starts
    inherit; Linux: nice 10)."""
    if sys.platform == "win32":
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        if not k.SetPriorityClass(k.GetCurrentProcess(), 0x00004000):
            raise SystemExit("SetPriorityClass failed: %d" % ctypes.get_last_error())
    else:
        os.nice(10)


def main():
    if "--" not in sys.argv:
        raise SystemExit(__doc__)
    cmd = sys.argv[sys.argv.index("--") + 1:]
    below()
    return subprocess.call(cmd)


if __name__ == "__main__":
    sys.exit(main())
