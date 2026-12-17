# -*- mode: python ; coding: utf-8 -*-
"""Build do aplicativo desktop em um unico .exe."""

hidden_imports = [
    # Importacoes dinamicas do uvicorn
    "uvicorn.loops.auto",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan.on",
    "uvicorn.lifespan.off",
    "uvicorn.logging",
    # starlette / python-multipart
    "python_multipart",
    # pywebview / pythonnet (plataforma Windows)
    "webview.platforms.winforms",
    "clr",
    # bandeja do Windows
    "pystray._win32",
]

a = Analysis(
    ["desktop_main.py"],
    pathex=["."],
    binaries=[],
    datas=[("app/static", "app/static")],
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "pytest"],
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
    name="GestorAiFace",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="app/static/icon.ico",
)
