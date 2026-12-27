from concurrent.futures import ThreadPoolExecutor
import hashlib, json, os, shutil, sys, tempfile
import transport
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FROZEN = getattr(sys, "frozen", False)
HOME = Path(os.environ["LOCALAPPDATA"]) / "HexAssistant" if FROZEN else ROOT
DATA = HOME / "data"
API = "https://api.github.com/repos/czgreat/aramhex-data/contents/"
FILES = ("heroes.json", "augments.json", "hero_augments.json","core_builds.json","item_metadata.json")

def fetch(path,size=0,extra=()):
    if size>500000:
        def chunk(start):
            end=min(size,start+300000)-1
            return fetch(path,extra=("-r",f"{start}-{end}"))
        with ThreadPoolExecutor(4) as pool:
            return b"".join(pool.map(chunk,range(0,size,300000)))

    headers={"Accept":"application/vnd.github.raw+json"}
    if extra:
        headers["Range"]="bytes="+extra[1]
    return transport.get(API+path,90,headers)

def read(folder=DATA):
    meta = json.loads((folder/"latest.json").read_bytes())
    tables = []
    for name in FILES:
        raw = (folder/name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != meta["files"][name]["sha256"]:
            raise ValueError(name+" 校验失败")
        tables.append(json.loads(raw))
    heroes, augs, stats = tables[:3]
    assert meta["mode"]=="normal" and heroes and augs and set(stats)==set(heroes)
    for row in stats.values():
        for key, val in row.items():
            assert key in augs and 0 <= val["wins"] <= val["games"]
    return (meta, *tables)


def initialize():
    """Bootstrap the user's mutable data outside the one-file extraction folder."""
    if not FROZEN:
        return
    source = ROOT / "data"
    DATA.mkdir(parents=True, exist_ok=True)
    try:
        current = read()[0]["seq"]
    except (OSError, KeyError, ValueError, AssertionError, TypeError):
        current = -1
    newer = json.loads((source / "latest.json").read_bytes())["seq"] > current
    with tempfile.TemporaryDirectory(dir=HOME) as work:
        for path in source.glob("*.json"):
            target = DATA / path.name
            if target.exists() and not (newer and path.name in (*FILES, "latest.json")):
                continue
            temp = Path(work) / path.name
            shutil.copyfile(path, temp)
            os.replace(temp, target)

def update():
    raw = fetch("latest.json")
    meta = json.loads(raw)
    try:
        if read()[0]["seq"] >= meta["seq"]:
            return "本地已是最新数据"
    except (OSError, ValueError, AssertionError, KeyError):
        pass
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        folder = Path(tmp)
        (folder/"latest.json").write_bytes(raw)
        for name in FILES:
            (folder/name).write_bytes(fetch(meta["path"]+"/"+name,meta["files"][name]["size"]))
        read(folder)
        DATA.mkdir(exist_ok=True)
        for name in (*FILES,"latest.json"):
            os.replace(folder/name, DATA/name)
    return "已更新至 "+meta["patch"]

def order(hero, stats):
    base = hero["wins"]/hero["games"]
    return sorted(((k,(v["wins"]+300*base)/(v["games"]+300)) for k,v in stats.items()
                   if v["games"]), key=lambda x:-x[1])
