# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
import sys
src = Path(SPECPATH)
runtime = []
for name in ('msvcp140.dll', 'msvcp140_1.dll'):
    candidates = [Path(sys.prefix)/'Scripts'/name, Path(sys.prefix)/name, src/'assets'/name]
    dll = next((p for p in candidates if p.is_file()), None)
    if dll is None:
        raise FileNotFoundError(f'{name} missing. Install requirements-build.txt in your venv.')
    runtime.append((str(dll), '.'))
title = '海克斯大乱斗助手'
assets = [(str(src / 'assets' / 'icons' / '*.png'), 'assets/icons'),
          (str(src / 'assets' / '*.json'), 'assets'),
          (str(src / 'branding' / 'HexAssistant.ico'), 'branding'),
          (str(src / 'assets' / '*.onnx'), 'assets'),
          (str(src / 'assets' / '*.otf'), 'assets'),
          (str(src / 'portraits.npz'), '.'),
          (str(src / 'data' / '*.json'), 'data')]
a = Analysis([str(src/'assistant.py')], pathex=[str(src)], binaries=runtime, datas=assets,
             hiddenimports=['PIL.IcoImagePlugin','PIL.PngImagePlugin'],
             hookspath=[],runtime_hooks=[],excludes=[],noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name=title, debug=False,
          bootloader_ignore_signals=False,strip=False,upx=False,console=False,
          icon=str(src/'branding'/'HexAssistant.ico'),
          version=str(src/'branding'/'version.txt'))
