"""Score routes within one population. Extra items never get a fictitious joint win rate."""
import json
import math
from functools import lru_cache
from engine import ROOT

GROUPS=[set(s.split()) for s in (
    '3003 3004 3119 3040 3042 3121','3033 3036 6694 3302 3071',
    '3135 3137 8010','3053 3156 6673','3074 3748 6631 6698',
    '3100 3078 6662','3068 6664','3102 3814','3046 6675','6655 3118 2503',
    '3033 6609 3165 3075','3152 3146','3031 3124')]
BOOTS=set('3006 3008 3009 3020 3047 3111 3158'.split())
GROUPS.append(BOOTS)


@lru_cache(maxsize=1)
def index():
    return json.loads((ROOT/'assets/items.json').read_bytes())


def score(wins,n,pick,base):
    smooth=(wins+1000*base)/(n+1000)
    return round(65*smooth+25*math.sqrt(min(1,pick))+10*n/(n+1000),2)


def legal(ids,hero,reach):
    unique=set(ids)
    return (len(ids)==len(unique) and not (hero=='69' and unique&BOOTS)
            and not (reach<300 and '3085' in unique)
            and all(len(unique&group)<=1 for group in GROUPS))


def plans(app,hero):
    raw=app.builds.get(hero,[])
    base=app.h[hero]['win_rate']
    cores=sorted(raw,key=lambda r:score(r['wins'],r['games'],r['pick'],base),reverse=True)
    data=index()
    if data['patch']!=app.m['patch']:
        return []
    profile=data['heroes'][hero]
    options=profile['options']
    ranks={k:score(w,n,n/total,base) for k,(w,n,total,_) in options.items() if k in app.items}
    order=sorted(ranks,key=ranks.get,reverse=True)
    result=[]
    seen=set()
    for variant in range(6):
        seen_cores=set()
        for row in cores:
            core=row['items']
            if not legal(core,hero,profile['range']) or not set(core)<=app.items.keys():
                continue
            if frozenset(core) in seen_cores:
                continue
            seen_cores.add(frozenset(core))
            ids=core[:]
            for k in order:
                if k in BOOTS and legal(ids+[k],hero,profile['range']):
                    ids.append(k)
                    break
            skip=variant
            for k in order:
                if k in BOOTS or not legal(ids+[k],hero,profile['range']):
                    continue
                if skip:
                    skip-=1
                    continue
                ids.append(k)
                if len(ids)==6:
                    break
            signature=frozenset(ids)
            if len(ids)!=6 or signature in seen:
                continue
            seen.add(signature)
            core_score=score(row['wins'],row['games'],row['pick'],base)
            combined=.8*core_score+.2*sum(ranks[k] for k in ids[3:])/3
            result.append(dict(row,items=ids,score=combined,
                               variant=variant))
            if len(result)==3:
                return sorted(result,key=lambda r:(bool(r["variant"]),-r["score"]))
    return result
