"""Bellek sınırı: süreci (ve başlattığı alt süreçleri) en fazla N GB RAM kullanacak şekilde kısıtlar.

Windows'ta bir "Job Object" oluşturup süreci içine koyar; sınır aşılınca bilgisayar kilitlenmek
yerine Python `MemoryError` verir. Linux/macOS'ta RLIMIT_AS kullanılır.
"""
import ctypes
import sys

_is_nesnesi = None  # tutamaç kapanmasın diye modül düzeyinde saklanır


if sys.platform == "win32":
    from ctypes import wintypes

    class _IoSayaclari(ctypes.Structure):
        _fields_ = [(ad, ctypes.c_ulonglong) for ad in (
            "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount")]

    class _TemelSinirlar(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class _GenisSinirlar(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _TemelSinirlar),
            ("IoInfo", _IoSayaclari),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    _GENIS_SINIR_BILGISI = 9  # JobObjectExtendedLimitInformation
    _IS_BELLEK_SINIRI = 0x00000200  # JOB_OBJECT_LIMIT_JOB_MEMORY

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.CreateJobObjectW.restype = wintypes.HANDLE
    _k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _k32.SetInformationJobObject.restype = wintypes.BOOL
    _k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _k32.QueryInformationJobObject.restype = wintypes.BOOL
    _k32.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p]
    _k32.GetCurrentProcess.restype = wintypes.HANDLE
    _k32.AssignProcessToJobObject.restype = wintypes.BOOL
    _k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]


def sinirla(gb: float) -> None:
    """Bu süreci ve alt süreçlerini toplam `gb` GB bellekle sınırla."""
    global _is_nesnesi
    bayt = int(gb * 1024 ** 3)
    if sys.platform != "win32":
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (bayt, bayt))
        return
    if _is_nesnesi is not None:
        return
    is_nesnesi = _k32.CreateJobObjectW(None, None)
    if not is_nesnesi:
        raise ctypes.WinError(ctypes.get_last_error())
    bilgi = _GenisSinirlar()
    bilgi.BasicLimitInformation.LimitFlags = _IS_BELLEK_SINIRI
    bilgi.JobMemoryLimit = bayt
    if not _k32.SetInformationJobObject(is_nesnesi, _GENIS_SINIR_BILGISI, ctypes.byref(bilgi), ctypes.sizeof(bilgi)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not _k32.AssignProcessToJobObject(is_nesnesi, _k32.GetCurrentProcess()):
        raise ctypes.WinError(ctypes.get_last_error())
    _is_nesnesi = is_nesnesi


def tepe_kullanim_gb() -> float | None:
    """Sınır konduğundan beri görülen en yüksek bellek kullanımı (GB)."""
    if sys.platform == "win32" and _is_nesnesi is not None:
        bilgi = _GenisSinirlar()
        if _k32.QueryInformationJobObject(_is_nesnesi, _GENIS_SINIR_BILGISI, ctypes.byref(bilgi), ctypes.sizeof(bilgi), None):
            return bilgi.PeakJobMemoryUsed / 1024 ** 3
    try:
        import psutil
        bilgi = psutil.Process().memory_info()
        return getattr(bilgi, "peak_wset", bilgi.rss) / 1024 ** 3
    except ImportError:
        return None
