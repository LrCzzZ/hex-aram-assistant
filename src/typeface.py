"""Temporary, process-local fallback for PCs without Chinese display fonts."""
import ctypes as ct
import os, sys
from pathlib import Path
from PIL import ImageFont
from engine import ROOT

PRIVATE_FONT=ROOT/'assets'/'HexAssistantSC.otf'
WINFONTS=Path(os.environ['WINDIR'])/'Fonts'
SYSTEM_FONTS=[WINFONTS/'msyh.ttc',WINFONTS/'msyhbd.ttc']
embedded=("--self-test" in sys.argv and "--bundled-font" in sys.argv) or not all(p.is_file() for p in SYSTEM_FONTS)
FAMILY='Hex Assistant SC' if embedded else 'Microsoft YaHei UI'

def prepare():
    if embedded:
        add=ct.windll.gdi32.AddFontResourceExW
        add.argtypes=[ct.c_wchar_p,ct.c_uint,ct.c_void_p]
        add.restype=ct.c_int
        if not add(str(PRIVATE_FONT),0x10,None):
            raise OSError('Cannot load the bundled font')

def font(px,bold=False):
    try:
        return ImageFont.truetype(str(PRIVATE_FONT if embedded else SYSTEM_FONTS[bool(bold)]),px)
    except OSError:
        return ImageFont.truetype(str(PRIVATE_FONT),px)
