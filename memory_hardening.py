import ctypes
import ctypes.util
import logging
import platform

logger = logging.getLogger("C2-MemHardening")

_IS_LINUX = platform.system() == "Linux"

if _IS_LINUX:
    _libc = ctypes.CDLL(ctypes.util.find_library("c"), use_errno=True)
    _MADV_DONTDUMP = 16
    _PR_SET_DUMPABLE = 4


def harden_process() -> None:
    if not _IS_LINUX:
        logger.info("memory hardening: not on Linux, skipping")
        return
    try:
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        _libc.prctl(_PR_SET_DUMPABLE, 0, 0, 0, 0)
        logger.info("memory hardening: core dumps + ptrace disabled")
    except Exception as e:
        logger.warning("memory hardening failed: %s", e)


def lock_memory(ptr: int, size: int) -> bool:
    if not _IS_LINUX:
        return False
    try:
        ret = _libc.mlock(ctypes.c_void_p(ptr), ctypes.c_size_t(size))
        if ret != 0:
            return False
        _libc.madvise(ctypes.c_void_p(ptr), ctypes.c_size_t(size),
                      _MADV_DONTDUMP)
        return True
    except Exception:
        return False


def unlock_memory(ptr: int, size: int) -> None:
    if not _IS_LINUX:
        return
    try:
        _libc.munlock(ctypes.c_void_p(ptr), ctypes.c_size_t(size))
    except Exception:
        pass
