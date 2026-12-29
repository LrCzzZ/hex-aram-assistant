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


# Only explicit upgrade targets and conservative stat affinities are used.
UPGRADE={'1318':'3157','1320':'6676','1336':'3031','1379':'124011','2140':'3074',
         '2143':'6610','2157':'6333','3150':'4646'}
AFFINITY={'1041':'Health','1353':'Health','1328':'CriticalStrike','1080':'CriticalStrike',
          '1118':'CriticalStrike','2100':'CooldownReduction','2010':'AttackSpeed'}


def synergy(app,hero,held,bought):
    if not held or index()['patch']!=app.m['patch']:
        return {},''
    profile=index()['heroes'][hero]
    boost={}
    notes=[]
    for aug in held:
        if aug=='3081' and not any(k in profile['options'] and k not in BOOTS for k in bought):
            offers=sorted(profile.get('weapon',[]),key=lambda r:r[1]/r[2],reverse=True)
            if offers:
                for k,w,n,style in offers:
                    boost[k]=max(boost.get(k,0),6*w/n)
                notes.append('命运首件参考 '+' / '.join(
                    ('' if s=='不拆' else s+' ')+app.items[k]['name']+f' {w/n:.1%}'
                    for k,w,n,s in offers[:2]))
        if aug in UPGRADE and UPGRADE[aug] in app.items:
            k=UPGRADE[aug]
            boost[k]=12
            notes.append('升级联动 '+app.items[k]['name'])
        if aug in AFFINITY:
            for k,v in app.items.items():
                if AFFINITY[aug] in v.get('types',[]):
                    boost[k]=max(boost.get(k,0),2)
            notes.append('属性参考 '+app.a[aug]['name'])
    return boost,' · '.join(notes)


def plans(app,hero,boost=None):
    raw=app.builds.get(hero,[])
    base=app.h[hero]['win_rate']
    cores=sorted(raw,key=lambda r:score(r['wins'],r['games'],r['pick'],base),reverse=True)
    data=index()
    if data['patch']!=app.m['patch']:
        return []
    profile=data['heroes'][hero]
    options=profile['options']
    ranks={k:score(w,n,n/total,base) for k,(w,n,total,_) in options.items() if k in app.items}
    boost=boost or {}
    order=sorted(ranks,key=lambda k:ranks[k]+boost.get(k,0),reverse=True)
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
            bonus=sum(boost.get(k,0) for k in ids if k not in BOOTS)
            combined=min(100,combined+min(12,bonus))
            result.append(dict(row,items=ids,score=combined,
                               variant=variant))
            if len(result)==3:
                return sorted(result,key=lambda r:(bool(r["variant"]),-r["score"]))
    return result
