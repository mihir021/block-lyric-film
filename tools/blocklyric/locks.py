"""File locks between several Blenders, the same on Linux, macOS and Windows.

    lock(f)               wait until f is ours alone
    lock(f, shared=True)  wait, but share it with others who also share
    lock(f, wait=False)   raises OSError at once if somebody else has it
    unlock(f)
A lock goes away by itself when its program ends.
"""
try:
    import fcntl
except ImportError:
    fcntl = None

if fcntl:
    def lock(f, shared=False, wait=True):
        fcntl.flock(f, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | (0 if wait else fcntl.LOCK_NB))

    def unlock(f):
        fcntl.flock(f, fcntl.LOCK_UN)
else:
    import ctypes
    import msvcrt
    from ctypes import wintypes

    class _Overlapped(ctypes.Structure):
        _fields_ = [("Internal", ctypes.c_void_p), ("InternalHigh", ctypes.c_void_p), ("Offset", wintypes.DWORD), ("OffsetHigh", wintypes.DWORD), ("hEvent", wintypes.HANDLE)]

    _k = ctypes.WinDLL("kernel32", use_last_error=True)
    _k.LockFileEx.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(_Overlapped)]
    _k.LockFileEx.restype = wintypes.BOOL
    _k.UnlockFileEx.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(_Overlapped)]
    _k.UnlockFileEx.restype = wintypes.BOOL

    def lock(f, shared=False, wait=True):
        flags = (0 if shared else 2) | (0 if wait else 1)               # LOCKFILE_EXCLUSIVE_LOCK, LOCKFILE_FAIL_IMMEDIATELY
        if not _k.LockFileEx(msvcrt.get_osfhandle(f.fileno()), flags, 0, 1, 0, ctypes.byref(_Overlapped())):
            raise ctypes.WinError(ctypes.get_last_error())

    def unlock(f):
        if not _k.UnlockFileEx(msvcrt.get_osfhandle(f.fileno()), 0, 1, 0, ctypes.byref(_Overlapped())):
            raise ctypes.WinError(ctypes.get_last_error())
