# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['Upload_Masv_log.py'],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=['mysql', 'mysql.connector', 'mysql.connector.locales.eng', 'mysql.connector.plugins.mysql_native_password', 'win32net', 'win32netcon'],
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
    name='Upload_Masv_log',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
