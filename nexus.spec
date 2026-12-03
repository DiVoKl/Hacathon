# PyInstaller recipe for NEXUS.exe - build with build_exe.bat (or: pyinstaller nexus.spec)
block_cipher = None

a = Analysis(
    ["nexus_app.py"],
    pathex=["."],
    datas=[
        ("nexus/templates", "nexus/templates"),
        ("nexus/static", "nexus/static"),
        ("nexus/data", "nexus/data"),
    ],
    hiddenimports=["sqlalchemy.dialects.sqlite", "sqlalchemy.sql.default_comparator"],
    excludes=["tkinter", "matplotlib", "numpy", "pandas", "PIL", "IPython", "pytest"],
    cipher=block_cipher,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="NEXUS",
    console=True,
    upx=False,
    runtime_tmpdir=None,
)
