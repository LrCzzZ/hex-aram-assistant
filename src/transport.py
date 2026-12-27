"""TLS requests for optional updates. No external tools are needed."""
import os, subprocess, urllib.request
from pathlib import Path

def get(url, timeout=45, headers=None):
    headers = headers or {}
    # Preserve the existing Windows TLS/proxy behavior when curl is available.
    curl=Path(os.environ['WINDIR'])/'System32'/'curl.exe'
    if curl.is_file():
        extra=[v for k,value in headers.items() for v in ('-H',k+': '+value)]
        return subprocess.check_output([str(curl),'-fsSL','--max-time',str(timeout),*extra,url],
            stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    req=urllib.request.Request(url,headers={'User-Agent':'HexAssistant/1.2',**headers})
    with urllib.request.urlopen(req,timeout=timeout) as res:
        return res.read()
