"""Generate the offline equipment index from the five aramhex-data tables and Data Dragon."""
import sys,json,hashlib
from pathlib import Path

src=Path(__file__).resolve().parents[1]/'src'
data=src/'data'
meta=json.loads((data/'latest.json').read_bytes())
folder=Path(sys.argv[1])
def table(name):
    file=name+'.json'
    raw=(folder/file).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=meta['files'][file]['sha256']:
        raise ValueError('Unexpected patch: '+file)
    return json.loads(raw)


items=json.loads((data/'item_metadata.json').read_bytes())
stats=table('hero_items')
holdings=table('hero_item_holdings')
games=table('equipment_recommendation_heroes')
all_games=table('equipment_heroes')
champions=json.loads((folder/'champion.json').read_bytes())['data']
ranges={v['key']:v['stats']['attackrange'] for v in champions.values()}
destiny=table('hero_augment_items')
output={}
for hero,row in stats.items():
    output[hero]={'range':ranges[hero],'options':{}}
    output[hero]['weapon']=[[s['item'],s['wins'],s['games'],s['style']]
                            for s in destiny[hero].get('3081',{}).get('items',[])
                            if not s['low_sample'] and s['games']>0]
    for k,v in items.items():
        boot='Boots' in v['types'] and k!='1001'
        if not boot and v['category']!='complete_equipment':
            continue
        count=(all_games if boot else games)[hero]['games']
        obs=(holdings if boot else stats)[hero].get(k)
        if obs and obs['games']>=100 and count:
            output[hero]['options'][k]=[obs['wins'],obs['games'],count,boot]
(src/'assets'/'items.json').write_text(json.dumps(dict(patch=meta['patch'],heroes=output),
                                            separators=(',',':')),encoding='utf8')
