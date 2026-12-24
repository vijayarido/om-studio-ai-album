"""Read-only system inspection (Phase 1 report on the target PC)."""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from ..config import APP_NAME, APP_VERSION, data_dir
from .photoshop import detect_photoshop


def _run(cmd: list[str], timeout: int = 6) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return (r.stdout or "").strip()
    except Exception:
        return ""


def _ram_gb() -> float | None:
    try:
        import psutil  # type: ignore
        return round(psutil.virtual_memory().total / (1024 ** 3), 1)
    except Exception:
        pass
    try:
        if sys.platform == "win32":
            import ctypes

            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

            st = MEMORYSTATUSEX()
            st.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                return round(st.ullTotalPhys / (1024 ** 3), 1)
        else:
            return round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / (1024 ** 3), 1)
    except Exception:
        pass
    return None


def _gpus() -> list[str]:
    out: list[str] = []
    if sys.platform == "win32":
        txt = _run(["powershell", "-NoProfile", "-Command",
                    "Get-CimInstance Win32_VideoController | "
                    "ForEach-Object { $_.Name + '|' + $_.AdapterRAM }"])
        for line in txt.splitlines():
            if "|" in line:
                name, ram = line.split("|", 1)
                try:
                    gb = round(int(ram) / (1024 ** 3), 1)
                    out.append(f"{name.strip()} ({gb} GB reported)")
                except Exception:
                    out.append(name.strip())
            elif line.strip():
                out.append(line.strip())
    else:
        txt = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"])
        if txt:
            out += [l.strip() for l in txt.splitlines() if l.strip()]
        elif Path("/usr/bin/lspci").exists():
            for line in _run(["lspci"]).splitlines():
                if any(k in line.lower() for k in ("vga", "3d controller", "display")):
                    out.append(line.split(": ", 1)[-1].strip())
    return out


def collect_system_info(save: bool = True) -> dict:
    """Inspect OS, CPU, RAM, GPU, disk, Python, Photoshop and known folders."""
    dd = data_dir()
    disk_free = None
    try:
        disk_free = round(shutil.disk_usage(str(dd if dd.exists() else Path.home())).free / (1024 ** 3), 1)
    except Exception:
        pass
    ps = detect_photoshop()
    one_click = Path(r"C:\Program Files\One Click Album 2024")
    ocr = ""
    if sys.platform != "win32":
        sys_note = "This report was generated on a non-Windows machine. Run the app on your Windows PC for the real Phase 1 report."
    else:
        sys_note = ""
    try:
        ocr = _run(["node", "--version"])
    except Exception:
        ocr = ""
    info = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "app": {"name": APP_NAME, "version": APP_VERSION, "data_dir": str(dd)},
        "os": platform.platform(),
        "platform": sys.platform,
        "python": sys.version.split()[0],
        "cpu": platform.processor() or platform.machine(),
        "cpu_count": os.cpu_count(),
        "ram_gb": _ram_gb(),
        "gpus": _gpus(),
        "disk_free_gb": disk_free,
        "photoshop": ps,
        "one_click_album_present": one_click.exists() if sys.platform == "win32" else None,
        "node": ocr,
        "note": sys_note,
    }
    if save:
        out_dir = dd / "reports"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "system_report.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info
