# -*- mode: python ; coding: utf-8 -*-
import os
import subprocess
from PyInstaller.utils.hooks import collect_dynamic_libs
from PyInstaller.utils.hooks import collect_all


def _resolve_build_version():
    ver = os.environ.get("BUILD_VERSION", "").strip().lstrip("vV")
    if not ver:
        try:
            ver = subprocess.check_output(
                ["git", "describe", "--tags", "--match", "v*", "--abbrev=0"],
                stderr=subprocess.DEVNULL,
                text=True,
            ).strip().lstrip("vV")
        except Exception:
            ver = "1.1.2"
    os.makedirs("build", exist_ok=True)
    path = os.path.join("build", "version.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write(ver)
    return path


datas = [('app.ico', '.'), ('CHANGELOG.md', '.'), (_resolve_build_version(), '.')]
binaries = []
hiddenimports = []
binaries += collect_dynamic_libs('onnxruntime')
tmp_ret = collect_all('rapidocr_onnxruntime')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['Automate.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='Cultivation-Auto',
    icon='app.ico',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
