"""Deteccao do ambiente: Windows nativo ou Wine/Proton (Bazzite e outros Linux)."""
import ctypes
import functools


@functools.lru_cache(maxsize=1)
def rodando_no_wine():
    """O ntdll do Wine exporta wine_get_version; o do Windows nao."""
    try:
        return hasattr(ctypes.WinDLL('ntdll'), 'wine_get_version')
    except (AttributeError, OSError):
        return False
