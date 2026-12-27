"""Build a local recognition index from Data Dragon sprites and client thumbnails.

Pass a folder with champion.json, champion0.png ... champion5.png from the same
Data Dragon release. Optional CommunityDragon client thumbnails: client<ID>.png.
"""
import sys
import json
from pathlib import Path
from PIL import Image
import numpy as np
from picks import ASSET, SCALES, DEMO, unit, tile


def samples(path):
    champions=json.loads((path/'champion.json').read_bytes())['data']
    images={}
    for v in champions.values():
        icon=v['image']
        key=v['key']
        if icon['sprite'] not in images:
            images[icon['sprite']]=Image.open(path/icon['sprite']).convert('RGB')
        x,y=icon['x'],icon['y']
        original=images[icon['sprite']].crop((x,y,x+icon['w'],y+icon['h']))
        other=path/('client'+key+'.png')
        alt=Image.open(other).convert('RGB') if other.exists() else original
        yield key,original,alt


def build(path):
    ids,records,examples=[],[],{}
    for key,sprite,client in samples(path):
        ids.append(key)
        records.append([tile(img,.85*s) for img in [sprite,client] for s in SCALES])
        if key in DEMO:
            examples[key]=np.asarray(sprite)
    features=unit(np.asarray(records)).astype(np.float16)
    np.savez_compressed(ASSET,ids=np.array(ids),features=features,examples=np.array([examples[k] for k in DEMO]))
    print('Indexed',len(ids),'champions,',ASSET.stat().st_size,'bytes')


if __name__=='__main__':
    build(Path(sys.argv[1]))
