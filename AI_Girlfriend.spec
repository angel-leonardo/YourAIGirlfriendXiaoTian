# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['D:\\Project\\Chat-AI Project\\girlfriend.py'],
    pathex=[],
    binaries=[],
    datas=[('D:\\Project\\Chat-AI Project\\config.txt', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pandas', 'numpy', 'scipy', 'matplotlib', 'sklearn', 'skimage', 'IPython', 'ipython', 'notebook', 'jupyterlab', 'jupyter', 'spyder', 'bokeh', 'plotly', 'altair', 'seaborn', 'statsmodels', 'sympy', 'astropy', 'dask', 'distributed', 'xarray', 'h5py', 'tables', 'numba', 'pyarrow', 'openpyxl', 'sqlalchemy', 'pytest', 'sphinx', 'nbformat', 'nbconvert', 'nltk', 'tensorflow', 'torch', 'keras'],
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
    name='AI_Girlfriend',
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
