"""Screen-only champion selection. Coordinates are relative to a 1920 x 1080 client."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
import hud
from vision import clean

ASSET = Path(__file__).with_name('portraits.npz')
SLOTS = tuple(564+88*i for i in range(10))
STRIP = (392, 6, 1410, 96)
HEADING = (713, 140, 1207, 228)
TITLES = (417, 593, 1503, 697)
SIDE = 16
YX = np.arange(SIDE) - (SIDE-1)/2
DISC = (YX[:,None]**2 + YX**2) < (SIDE/2)**2
SCALES = (.54,.60,.66,.73,.81,.90,1.0)
DEMO = ('22','157','103','4','81','99','11','238','51','10')


@dataclass(frozen=True)
class Choice:
    key: str
    x: int
    kind: str
    y: int


def unit(batch):
    """Remove uniform exposure/tint changes before comparing spatial patterns."""
    colors = batch[...,DISC,:].astype(np.float32)
    colors -= colors.mean(axis=-2,keepdims=True)
    mag = np.sqrt((colors*colors).sum(axis=(-2,-1),keepdims=True))
    return (colors/np.maximum(1,mag)).reshape((*colors.shape[:-2],-1))


def tile(img,scale,dx=0,dy=0):
    size=img.width
    a,b = size*((1-scale)/2+dx),size*((1-scale)/2+dy)
    width=size*scale
    return np.asarray(img.resize((SIDE,SIDE), Image.Resampling.BILINEAR,
                                 box=(a,b,min(size,a+width),min(img.height,b+width))))


@lru_cache(maxsize=1)
def bank():
    with np.load(ASSET,allow_pickle=False) as data:
        return data['ids'].tolist(), data['features'].astype(np.float32)


def portraits(strip,heroes,enhanced=False):
    ids,templates=bank()
    queries, slots = [],[]
    for center in SLOTS:
        left=center-36-STRIP[0]
        square=strip.crop((left,10,left+72,82))
        rgb = np.asarray(square)[10:-10,10:-10].astype(np.float32)
        gray = rgb.mean(axis=2)
        if (gray.std()<9 or gray.mean()<29 or gray.max()<80 or
                (rgb.max(axis=2)-rgb.min(axis=2)).mean()<9):
            continue   # empty, unlit or desaturated
        if enhanced and np.ptp(rgb,axis=2).mean()<=30 and (rgb-rgb.mean(axis=2,keepdims=True)).std(axis=(0,1)).mean()<6:
            continue  # neutral image or a uniformly tinted cooldown
        slots.append(center)
        queries.append([tile(square,.85,dx,dy)
                        for dx in (0,-.055,.055) for dy in (0,-.055,.055)])
    if not slots:
        return []
    probes=unit(np.asarray(queries))
    # Score each hero over its crop variants, then require a lead over other heroes.
    scores=np.einsum('sif,hvf->sihv',probes,templates,optimize=False).max(axis=(1,3))
    matches=[]
    for center,row in zip(slots,scores):
        j=int(row.argmax())
        score=float(row[j])
        if score>=.755 and score-np.partition(row,-2)[-2]>=.10 and ids[j] in heroes:
            matches.append(Choice(ids[j],center,'bench',94))
    return dedup(matches)


def dedup(items):
    # During swaps a portrait can appear in two positions for a frame.
    keys=[v.key for v in items]
    return [v for v in items if keys.count(v.key)==1]


def ocr(reader,img,zoom=1.5):
    gray=img.convert('L')
    if gray.getextrema()[1]<105:
        return []
    gray=gray.resize((round(img.width*zoom/4)*4,round(img.height*zoom)),Image.Resampling.BICUBIC)
    gray=gray.point(lambda p:max(0,min(255,(p-60)*1.8)))
    return [(x/zoom,y/zoom,word) for x,y,word in reader.words(gray)]


def as_text(words):
    return clean(''.join(w[2] for w in sorted(words)))


def identify(text,heroes):
    if len(text)<2:
        return None
    hits=[k for k,v in heroes.items() if text in (clean(v['title']),clean(v['name']))]
    return hits[0] if len(hits)==1 else None


def initial_cards(reader,band,heroes,zoom):
    words=ocr(reader,band,zoom)
    groups=[]
    for x,y,word in sorted(words):
        if not 10<y<band.height-8 or not clean(word):
            continue
        if not groups or x-groups[-1][-1][0]>68:
            groups.append([])
        groups[-1].append((x,y,word))
    result=[]
    for group in groups:
        k=identify(as_text(group),heroes)
        if not k:
            continue
        cx=TITLES[0]+(group[0][0]+group[-1][0])/2
        # Snap to a few pixels to make the overlay still during animations.
        result.append(Choice(k,round(cx/4)*4,'card',729))
    return dedup(result)


def own_pick(reader,read_box,heroes):
    # Read only the highlighted name. Other team members are never candidates.
    candidates=[]
    for i in range(5):
        top=170+120*i
        name=read_box((183,top,359,top+43))
        rgb=np.asarray(name).astype(np.int16)
        r,g,b=rgb.transpose(2,0,1)
        gold=(r>150)&(r>g+11)&(g>b+17)&(g>98)
        ratio=gold.mean()
        if ratio>.017:
            candidates.append((ratio,name,i))
    if len(candidates)!=1:
        return None
    _,name,i=candidates[0]
    key=identify(as_text(ocr(reader,name,2.5)),heroes)
    if key:
        return Choice(key,128,'self',247+120*i)


@lru_cache(maxsize=1)
def monochrome():
    # Project the very same cropped and mean-centered templates onto luminance.
    ids,features=bank()
    gray=features.reshape(*features.shape[:2],-1,3) @ np.array([.299,.587,.114],np.float32)
    return gray / np.maximum(1e-6,np.linalg.norm(gray,axis=-1,keepdims=True))


class SlotMemory:
    # Keep only a confirmed identity and timestamp, never a screenshot.
    def __init__(self):
        self.last={}
        self.known={}

    def accept(self,x,key,score,margin,now):
        previous=self.known.get(x)
        if score>=.72 and margin>=.09:
            if self.last.get(x)==key:
                self.known[x]=(key,now)
            self.last[x]=key
            return True
        self.last.pop(x,None)
        if previous and previous[0]==key and now-previous[1]<.90 and score>=.56 and margin>=.055:
            return True
        self.known.pop(x,None)
        return False

    def finish(self,choices,now):
        visible={c.x:c.key for c in choices if c.kind in ('waiting','bench')}
        for x in set(self.known)|set(self.last):
            if visible.get(x) not in (self.last.get(x),self.known.get(x,(None,))[0]) or x not in visible:
                self.known.pop(x,None)
                self.last.pop(x,None)
        for x,key in visible.items():
            if x in self.known and self.known[x][0]!=key:
                self.known.pop(x,None)
        for c in choices:
            if c.kind=='bench':
                self.accept(c.x,c.key,1,1,now)


@lru_cache(maxsize=1)
def regions():
    # Exclude the timer digits and one rotating quadrant from each comparison.
    y,x=np.nonzero(DISC)
    radial=(x-7.5)**2+(y-7.5)**2
    out=[]
    for quadrant in range(4):
        use=(radial>8)&(radial<55)&(((x>=8)*2+(y>=8))!=quadrant)
        vectors=monochrome()[...,use]
        vectors-=vectors.mean(axis=-1,keepdims=True)
        out.append((use,vectors/np.maximum(1e-6,np.linalg.norm(vectors,axis=-1,keepdims=True))))
    return out


def waiting_slots(strip,heroes,bench,memory=None,now=0):
    occupied={c.x for c in bench}
    used={c.key for c in bench}
    ids,_=bank()
    pending=[]
    for x in SLOTS:
        if x in occupied:
            continue
        l=x-36-STRIP[0]
        crop=strip.crop((l,10,l+72,82))
        colors=np.asarray(crop)[10:-10,10:-10]
        if np.ptp(colors,axis=2).mean()>30 or colors.std()<7:
            continue
        gray=crop.convert('L')
        probes=np.array([tile(gray,.85,dx,dy)[DISC] for dx in (0,-.055,.055)
                         for dy in (0,-.055,.055)],np.float32)
        probes-=probes.mean(axis=1,keepdims=True)
        probes/=np.maximum(1,np.linalg.norm(probes,axis=1,keepdims=True))
        scores=np.einsum('ij,hkj->ihk',probes,monochrome()).max(axis=(0,2))
        if scores.max()<.72:
            regional=[]
            for use,templates in regions():
                q=probes[:,use]
                q-=q.mean(axis=1,keepdims=True)
                q/=np.maximum(1e-6,np.linalg.norm(q,axis=1,keepdims=True))
                regional.append(np.einsum('ij,hkj->ihk',q,templates).max(axis=(0,2)))
            scores=np.maximum(scores,np.max(regional,axis=0)-.09)
        idx=int(scores.argmax())
        key=ids[idx]
        margin=scores[idx]-np.partition(scores,-2)[-2]
        good=(memory.accept(x,key,scores[idx],margin,now) if memory else
              scores[idx]>=.72 and margin>=.09)
        if key in heroes and key not in used and good:
            pending.append(Choice(key,x,'waiting',94))
    return dedup(pending)


class Reader:
    """The caller supplies a crop function. Never keep full screenshots."""
    def __init__(self,ocr_reader):
        self.ocr=ocr_reader
        self.note=''

    def scan(self,fetch,w,h,heroes,enhanced=False,memory=None):
        import time
        now=time.monotonic()
        result=self.read_frame(fetch,w,h,heroes,enhanced,memory,now)
        if memory is not None:
            memory.finish(result,now)
        return result

    def read_frame(self,fetch,w,h,heroes,enhanced,memory,now):
        if w<800 or not 1.66<=w/h<=1.89:
            return ()
        def grab(rect):
            x1,y1,x2,y2=rect
            part=fetch((round(w*x1/1920),round(h*y1/1080),round(w*x2/1920),round(h*y2/1080)))
            if part is None:
                raise InterruptedError('选人窗口已切换')
            return part.convert('RGB').resize((x2-x1,y2-y1),Image.Resampling.BILINEAR)
        strip=grab(STRIP)
        bench=portraits(strip,heroes,enhanced)
        self.note=''
        try:
            caption=as_text(ocr(self.ocr,grab(HEADING),1.5))
            choosing='选择你的英雄' in caption or ('选择' in caption and '英雄' in caption)
            if choosing or not bench:
                band=grab(TITLES)
                cards=initial_cards(self.ocr,band,heroes,1.5)
                if not centered(cards) and (choosing or cards):
                    for zoom in (1.0,1.85):
                        cards=initial_cards(self.ocr,band,heroes,zoom)
                        if centered(cards):
                            break
                if choosing or (len(cards)>=2 and centered(cards)):
                    # The central offer has priority. Reserve champions aren't
                    # alternatives until the opening choice is complete.
                    return tuple(cards) if centered(cards) else ()
            if bench:
                label=as_text(ocr(self.ocr,strip.crop((0,6,128,79)),2))
                if len(bench)==1 and not ('可用' in label or '可选' in label):
                    return ()
                current=own_pick(self.ocr,grab,heroes)
                if current and current.key not in {c.key for c in bench}:
                    bench.append(current)
        except (OSError,RuntimeError) as exc:
            if isinstance(exc,InterruptedError):
                raise
            self.note='中文识别不可用'
            if len(bench)<2:
                return ()
        if enhanced:
            try:
                waiting=waiting_slots(strip,heroes,bench,memory,now)
                if waiting and (bench or len(waiting)>=2 or any(word in as_text(ocr(self.ocr,strip.crop((0,6,128,79)),2)) for word in ('可选','可用'))):
                    bench.extend(waiting)
            except Exception:
                self.note='灰度识别不可用'
        return tuple(bench)


def centered(cards):
    if len(cards) not in (2,3):
        return False
    gaps=[b.x-a.x for a,b in zip(cards,cards[1:])]
    return abs(cards[0].x+cards[-1].x-1920)<105 and all(225<gap<445 for gap in gaps)


def best(choices,heroes):
    eligible=[c for c in choices if c.kind!='waiting' and c.key in heroes and heroes[c.key]['games']>0]
    return max(eligible,key=lambda c:(heroes[c.key]['win_rate'],c.kind=='self',
                                      heroes[c.key]['games']),default=None)


def stable(previous,current):
    """Drop disappearing labels immediately, verify any new slot on two frames."""
    if not current or not previous:
        return ()
    seen=[c for c in current if any(
          p.key==c.key and (p.kind==c.kind or (p.kind,c.kind)==("bench","waiting")) and p.y==c.y and abs(c.x-p.x)<=8 for p in previous)]
    if current[0].kind=='card' and len(seen)!=len(current):
        return ()
    return tuple(seen) if any(c.kind!='self' for c in seen) else ()



def overlay(heroes,options,w,h):
    """Position each label beside its slot. The painted window is mouse-transparent."""
    leader=best(options,heroes)
    scale=min(w/1920,h/1080)
    layer=Image.new('RGBA',(w,round(h*.772)))
    draw=ImageDraw.Draw(layer)

    def point(x,y):
        return round(x*w/1920),round(y*h/1080)

    def panel(x,y,width,height,fill,stroke):
        draw.rounded_rectangle((*point(x,y),*point(x+width,y+height)),max(3,round(7*scale)),
                               fill=fill,outline=stroke,width=max(1,round(1.7*scale)))

    def label(x,y,s,size,color,anchor='mm',limit=None):
        n=max(10,round(size*scale))
        while limit and n>9 and draw.textlength(s,font=hud.font(n,True))>limit*scale:
            n-=1
        draw.text(point(x,y),s,anchor=anchor,font=hud.font(n,True),fill=color)

    for item in options:
        if item.key not in heroes:
            continue
        hero=heroes[item.key]
        pick=item==leader
        accent=hud.MINT if pick else '#637994'
        bg='#53e4c8' if pick else (8,18,32,242)
        fg='#06252c' if pick else hud.WHITE
        x,y=item.x,item.y
        rate=f"{hero['win_rate']:.1%}"
        if item.kind=='waiting':
            panel(x-41,y,82,54,(18,25,38,235),hud.GOLD)
            label(x,y+15,rate,19,hud.GOLD)
            label(x,y+39,'待解锁',14,hud.DUST)
        elif item.kind=='card':
            panel(x-137,y,274,54,bg,accent)
            label(x-120,y+26,('首选  ' if pick else '')+hero['name'],22,fg,'lm',153)
            label(x+120,y+26,rate,24,fg,'rm')
            if pick:
                panel(x-100,y+61,200,34,(7,30,42,245),hud.MINT)
                label(x,y+78,'国服胜率最高',19,hud.MINT)
        else:
            panel(x-41,y,82,34,bg,accent)
            label(x,y+17,rate,21,fg)
            if pick:
                draw.rounded_rectangle((*point(x-39,y-81),*point(x+39,y-4)),
                                       radius=round(7*scale),outline=hud.MINT,width=max(2,round(4*scale)))
    if leader and leader.kind!='card':
        hero=heroes[leader.key]
        panel(1424,16,246,83,(7,25,36,245),hud.MINT)
        label(1440,40,('保留  ' if leader.kind=='self' else '首选  ')+hero['name'],24,hud.MINT,'lm',214)
        label(1440,74,f"国服胜率   {hero['win_rate']:.2%}",19,hud.WHITE,'lm')
    locked=max((c for c in options if c.kind=='waiting' and c.key in heroes),
               key=lambda c:heroes[c.key]['win_rate'],default=None)
    if locked:
        v=heroes[locked.key]
        panel(1680,16,230,83,(7,25,36,245),hud.GOLD)
        label(1694,40,'等待  '+v['name'],22,hud.GOLD,'lm',200)
        label(1694,74,f"国服胜率   {v['win_rate']:.2%}",18,hud.WHITE,'lm')
    bounds=layer.getbbox()
    if not bounds:
        return None
    return layer.crop(bounds),bounds[0],bounds[1]


def example():
    """A local analytics preview. Recognition uses the same path as a live crop."""
    image=Image.new('RGB',(1920,1080),'#0b1525')
    d=ImageDraw.Draw(image)
    d.text((459,50),'可用',font=hud.font(26,True),fill=hud.GOLD,anchor='mm')
    with np.load(ASSET,allow_pickle=False) as src:
        for x,icon in zip(SLOTS,src['examples']):
            square=Image.fromarray(icon).resize((72,72),Image.Resampling.LANCZOS)
            image.paste(square,(x-36,16))
    return image


def preview_strip(heroes,options):
    """Preview a narrow, non-interactive strip over the normal application."""
    bg=example().convert('RGBA')
    front,x,y=overlay(heroes,options,*bg.size)
    bg.alpha_composite(front,(x,y))
    return bg.crop((378,0,1700,150))
