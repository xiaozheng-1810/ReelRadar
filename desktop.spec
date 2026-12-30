# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller onedir configuration for 归领素材雷达 (ChanmamaLiveManager).

Entry: backend/run_server.py. The built frontend is copied into the bundle as
`frontend_dist`; runtime data is never bundled and written to
%LOCALAPPDATA%\\ChanmamaLiveManager by app.config when frozen.
"""

from pathlib import Path

ROOT = Path(SPECPATH).resolve()

hiddenimports = [
    # uvicorn loads these by string/importlib at runtime.
    "app.main",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.loops.auto",
    "uvicorn.lifespan.on",
    # Playwright is imported inside TargetCrawler._launch(); keep its sync API,
    # hidden modules and bundled node driver discoverable in the frozen app.
    "playwright",
    "playwright.sync_api",
    "playwright.async_api",
    "playwright._impl._driver",
    "greenlet",
]

a = Analysis(
    [str(ROOT / "backend" / "run_server.py")],
    pathex=[str(ROOT / "backend")],
    binaries=[],
    datas=[(str(ROOT / "frontend" / "dist"), "frontend_dist")],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "_pytest"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ChanmamaLiveManager",
    icon=str(ROOT / "frontend" / "public" / "app-icon.ico"),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="ChanmamaLiveManager",
)
