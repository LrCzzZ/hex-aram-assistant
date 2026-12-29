"""Optional per-game augment ledger and hero-specific ARAMKit pairs."""
from pathlib import Path
import json
import re
import threading
import time
import os
import sites
import native


def parse(page,patch,augments):
    if f'游戏版本: v{patch}"' not in page:
        return {}
    sections=page.split('海克斯组合',1)
    if len(sections)<2:
        return {}
    # Asset numbers differ across providers. Only accept unique, exact names.
    index={}
    for k,v in augments.items():
        index.setdefault(v['name'],[]).append(k)
    pairs={}
    for row in sections[1].split('class="detail-list-row"')[1:]:
        row=row.split('</div>',1)[0]
        if 'augment-combination-entry' not in row:
            continue
        names=re.findall(r'<strong>([^<>]+)</strong>',row)
        if len(names)<3 or not re.fullmatch(r'\d+(?:\.\d+)?%',names[2]):
            continue
        if any(len(index.get(name,[]))!=1 for name in names[:2]):
            continue
        a,b=(index[name][0] for name in names[:2])
        rate=float(names[2][:-1])
        if a!=b and 0<rate<=100:
            pairs['+'.join(sorted((a,b)))]=rate
    return pairs


def lookup(pairs,owned,key):
    return [(a,pairs[token]) for a in owned
            if (token:='+'.join(sorted((a,key)))) in pairs]


class Records:
    def __init__(self):
        self.session=None
        self.owned=[]
        self.offer=()
        self.until=0
        self.down=set()
        self.pairs={}
        self.requested=set()
        self.guess=None
        self.mouse=False
        self.inferred=set()
        self.recent=None

    def click(self,point,game,layout,cards,now):
        if not point or len(cards) not in (3,4) or any(c.fuzzy or not c.key for c in cards):
            return
        x=(point[0]-game.x-game.w/2)/game.h-layout.offset
        y=(point[1]-game.y)/game.h-layout.level
        # Ignore reroll buttons, gaps and the occupied HUD.
        if not -.089<y<.16:
            return
        for i,c in enumerate(cards):
            if abs(x-(i-(len(cards)-1)/2)*layout.step)<layout.step*.34:
                self.guess=(c.key,cards,now,0)

    def observe(self,raw,now):
        if not self.guess:
            return
        key,before,at,miss=self.guess
        if now-at>2.8 or (raw and raw!=before):
            self.guess=None
        elif not raw:
            if not miss:
                self.guess=(key,before,at,1)
            else:
                self.guess=None
                if key not in self.owned and len(self.owned)<6:
                    self.remember(key)
                    self.inferred.add(key)
                    self.recent=key
        elif miss or now-at>1.1:
            self.guess=None

    def enter(self,session):
        if self.session!=session:
            self.session=session
            self.owned.clear()
            self.offer=()
            self.guess=None
            self.inferred.clear()
            self.recent=None

    def remember(self,key):
        if key and key not in self.owned and len(self.owned)<6:
            self.owned.append(key)

    def refresh(self,token,slug,augs):
        if not re.fullmatch(r"\d+\.\d+",token[0]) or not token[1].isdigit() or token in self.requested or not re.fullmatch('[a-z0-9-]+',slug):
            return
        self.requested.add(token)

        def load():
            try:
                patch,hero=token
                path=Path(os.environ['LOCALAPPDATA'])/'HexAssistant'/'pairs'/f'{patch}-{hero}.json'
                if path.exists():
                    try:
                        data=json.loads(path.read_bytes())
                        if (isinstance(data,dict) and data and all(re.fullmatch(r'\d+\+\d+',k)
                                and isinstance(v,(float,int)) and 0<v<=100 for k,v in data.items())):
                            self.pairs[token]=data
                            if time.time()-path.stat().st_mtime<86400:
                                return
                    except (OSError,ValueError):
                        pass
                data=parse(sites.download(sites.AK+'/'+slug),patch,augs)
                if data:
                    self.pairs[token]=data
                    path.parent.mkdir(parents=True,exist_ok=True)
                    tmp=path.with_suffix('.tmp')
                    tmp.write_text(json.dumps(data),encoding='utf8')
                    tmp.replace(path)
            except Exception:
                pass  # no effect on the independent domestic data or OCR

        threading.Thread(target=load,daemon=True).start()

    def update(self,app,game,hero,cards,now):
        token=(app.m['patch'],hero)
        self.enter((game.handle,token))
        if cards:
            self.recent=None
            self.offer=cards
            self.until=now+8
        keys={n for n in range(5) if native.key_down(48+n)&0x8000}
        if native.key_down(17)&native.key_down(18)&0x8000:
            for n in sorted(keys-self.down):
                self.guess=None
                if not n:
                    if self.owned:
                        self.inferred.discard(self.owned.pop())
                elif now<self.until and n<=len(self.offer):
                    card=self.offer[n-1]
                    if not card.fuzzy and card.key in app.a:
                        if self.owned and self.owned[-1]==self.recent and self.recent in self.inferred:
                            self.inferred.discard(self.owned.pop())
                        self.remember(card.key)
        self.down=keys
        if self.owned and hero in app.rows:
            self.refresh(token,app.rows[hero][0],app.a)
        pairs=self.pairs.get(token,{})
        owned='、'.join(('推测·' if k in self.inferred else '')+app.a[k]['name'] for k in self.owned if k in app.a)
        details=[]
        for c in cards:
            matches=lookup(pairs,self.owned,c.key) if c.key and not c.fuzzy else []
            details.append('  '.join(f"配{app.a[k]['name']} {rate:g}%" for k,rate in matches if k in app.a))
        winner=None
        if (self.owned and not self.inferred and cards and all(details)
                and all(not c.fuzzy and c.key in app.stats[hero] for c in cards)):
            # Compare only complete matrices. This is a preference score, not a win rate.
            matrix=[lookup(pairs,self.owned,c.key) for c in cards]
            if all(len(row)==len(self.owned) for row in matrix):
                def score(c):
                    stat=app.stats[hero][c.key]
                    base=(stat['wins']+300*app.h[hero]['win_rate'])/(stat['games']+300)
                    linked=lookup(pairs,self.owned,c.key)
                    return .7*base+.3*sum(p for k,p in linked)/(100*len(linked))
                winner=max(cards,key=score).key
        return owned,tuple(details),winner
