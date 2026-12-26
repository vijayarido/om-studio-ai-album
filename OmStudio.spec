# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec: one-file Windows EXE for Om Studio AI Album."""
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [
    ("om_studio/web", "om_studio/web"),
    ("om_studio/resources/fonts", "om_studio/resources/fonts"),
    ("om_studio/resources/cascades", "om_studio/resources/cascades"),
    ("assets/icon.ico", "assets"),
]
# OpenCV Haar cascades used for offline face detection.
datas += collect_data_files("cv2", includes=["data/*.xml"])

hiddenimports = (
    collect_submodules("uvicorn")
    + collect_submodules("psd_tools")
    # psd-tools imports these lazily for layer effects/vector shapes.
    + ["h11", "tkinter", "tkinter.filedialog", "aggdraw",
       "scipy", "scipy.ndimage", "scipy.interpolate", "scipy.spatial"]
)

a = Analysis(
    ["run.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["playwright", "pytest", "matplotlib", "IPython"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="OmStudioAIAlbum",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon="assets/icon.ico",
)
