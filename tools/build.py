"""Create and test the Windows portable ZIP using only files in this checkout."""
from pathlib import Path
import hashlib
import os
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
OUT = ROOT / 'dist'
APP = '海克斯大乱斗助手'
GUIDES = ['先读我.txt', '使用手册.html', '第三方许可.txt']


def build():
    if sys.platform != 'win32' or sys.maxsize < 2**32:
        raise SystemExit('Build with 64-bit Python on Windows.')
    subprocess.run([sys.executable, '-X', 'utf8', '-m', 'PyInstaller',
                    '--noconfirm', '--workpath', str(ROOT / 'build'),
                    '--distpath', str(OUT), '--log-level', 'WARN',
                    'HexAssistant.spec'], cwd=SRC, check=True)
    exe = OUT / f'{APP}.exe'
    files = [exe, *(ROOT / 'docs' / name for name in GUIDES)]
    archive = OUT / f'{APP}-v1.6.1-Win64-免安装.zip'
    # Publish only if a new user can run the extracted binary with bundled fonts.
    with tempfile.TemporaryDirectory(dir=OUT) as temp:
        stage = Path(temp)
        candidate = stage / archive.name
        with ZipFile(candidate, 'w', ZIP_DEFLATED, compresslevel=9) as z:
            for file in files:
                z.write(file, file.name, ZIP_STORED if file == exe else ZIP_DEFLATED)
        with ZipFile(candidate) as z:
            if z.testzip() is not None or z.namelist() != [f.name for f in files]:
                raise RuntimeError('Invalid portable archive')
            z.extractall(stage)
        profile = stage / 'profile'
        profile.mkdir()
        subprocess.run([str(stage / exe.name), '--self-test', '--bundled-font'],
                       cwd=stage, env={**os.environ, 'LOCALAPPDATA': str(profile)},
                       check=True, timeout=90)
        candidate.replace(archive)
    print(archive)
    with archive.open('rb') as f:
        print('SHA-256', hashlib.file_digest(f, 'sha256').hexdigest())


if __name__ == '__main__':
    build()
