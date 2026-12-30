"""윈도우에 Visual C++ 구성 요소가 없어도 돌아가도록 함께 설치된 DLL을 먼저 불러온다."""
import os, sys
if os.name == "nt":
    import ctypes
    for d in (sys.prefix, os.path.join(sys.prefix, "Scripts")):
        for n in ("vcruntime140.dll", "vcruntime140_1.dll", "msvcp140.dll", "msvcp140_1.dll"):
            p = os.path.join(d, n)
            if os.path.exists(p):
                try: ctypes.WinDLL(p)
                except OSError: pass
