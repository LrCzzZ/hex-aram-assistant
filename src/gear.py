"""An independent equipment window. Only this application's HWND receives input."""
import ctypes as ct
import json
from functools import lru_cache
import routes
import inventory
import engine
import os
from pathlib import Path
from PIL import Image,ImageDraw
import hud
import native

DEFAULT=dict(x=.015,y=.75,zoom=100,alpha=94,locked=False,fold=False)
SETTINGS=Path(os.environ['LOCALAPPDATA'])/'HexAssistant'/'equipment.json'
WIDTH=416
HEADER=42


def clamp(value,lo,hi):
    return max(lo,min(hi,value))


def settings(path):
    try:
        d=json.loads(path.read_bytes())
        return dict(x=clamp(float(d['x']),0,1),y=clamp(float(d['y']),0,1),
                    zoom=clamp(int(d['zoom']),70,150),alpha=clamp(int(d['alpha']),30,100),
                    locked=bool(d['locked']),fold=bool(d['fold']))
    except (OSError,ValueError,TypeError,KeyError,OverflowError):
        return DEFAULT.copy()


@lru_cache(maxsize=180)
def icon(k):
    try:
        with Image.open(engine.ROOT/'assets'/'icons'/f'{int(k)}.png') as im:
            return im.convert('RGBA').resize((42,42),Image.Resampling.LANCZOS)
    except (ValueError,OSError):
        return None


def render(app,key,cfg,small,active=False,bought=(),pin=None,visible=None,held=(),pinned_plan=None):
    try:
        boost,note=routes.synergy(app,key,held,bought)
        plans=routes.plans(app,key,boost)
        if pin and not any(tuple(v['items'])==pin for v in plans):
            # Preserve the exact pinned plan, even when new affinities change the shortlist.
            if pinned_plan and tuple(pinned_plan['items'])==pin and plans:
                plans=[pinned_plan]+plans[:2]
        planned=[inventory.track(row,bought,app.items) for row in plans]
        planned.sort(key=lambda row:(tuple(row['items'])!=pin,-row['priority']))
        if visible is not None:
            visible.extend(planned[:1] if small else planned[:3])
    except Exception:
        planned=[]
        note=''
    rows=(planned or app.builds.get(key,[]))[:1 if small else 3]
    step=104 if planned else 70
    if not rows:
        return None
    image=Image.new('RGBA',(WIDTH,HEADER+step*len(rows)+6+(28 if note else 0)))
    d=ImageDraw.Draw(image)
    def text(x,y,s,c=hud.WHITE,size=15):
        while size>10 and d.textlength(s,font=hud.font(size,True))>WIDTH-x-12:
            size-=1
        d.text((x,y),s,font=hud.font(size,True),fill=c,anchor='lm')
    d.rounded_rectangle((0,0,WIDTH-1,image.height-1),11,fill=(7,20,36,251),
                        outline=hud.MINT if active else '#506681')
    text(14,21,app.h[key]['name']+'  /  '+('拖动 · 滚轮缩放' if active else '后三件推算 · Alt'),hud.MINT)
    text(259,21,'解锁' if cfg['locked'] else '锁定',hud.GOLD,14)
    text(316,21,'展开' if cfg['fold'] else '折叠',hud.DUST,14)
    text(377,21,'×',hud.WHITE,22)
    for i,row in enumerate(rows):
        y=HEADER+i*step
        d.line((12,y,WIDTH-12,y),fill='#263951')
        displayed=row.get('display',row['items'])
        names=[app.items.get(k,{}).get('name',k) for k in displayed]
        if planned:
            pinned=tuple(row['items'])==pin
            accent=hud.GOLD if pinned else hud.MINT if not i else hud.DUST
            text(10,y+16,('锁' if pinned else str(i+1))+f"  核心胜率 {row['win']:.1%}   出场 {row['pick']:.1%}   {row['games']:,} 局",accent,13)
            for j,(k,name) in enumerate(zip(displayed,names)):
                x=15+66*j
                item=icon(k)
                if item:
                    image.alpha_composite(item,(x+6,y+31))
                else:
                    text(x+5,y+51,name[:3],hud.GOLD,13)
                d.rounded_rectangle((x+5,y+30,x+49,y+74),4,outline=accent if j<3 else '#576782')
                badge=('已购' if k in row['done'] else '冲突' if k in row['blocked'] else
                       '下件' if k==row['next'] else '散件' if k in row['parts'] else '')
                if badge:
                    color=('#ff9b86' if badge=='冲突' else hud.MINT if badge=='下件' else hud.GOLD)
                    d.rectangle((x+6,y+56,x+47,y+72),fill=color)
                    d.text((x+27,y+64),badge,font=hud.font(12,True),fill='#0b1525',anchor='mm')
                title=name
                if len(title)>5:
                    split=(len(title)+1)//2
                    for offset,part in enumerate((title[:split],title[split:])):
                        d.text((x+27,y+82+offset*11),part,font=hud.font(10,True),fill=hud.WHITE,anchor='mm')
                else:
                    d.text((x+27,y+88),title,font=hud.font(12,True),fill=hud.WHITE,anchor='mm')
            text(312,y+16,('备选 ' if row['variant'] else '评分 ')+f"{row['score']:.1f}",hud.GOLD,14)
            continue
        text(14,y+21,' → '.join(names),hud.MINT if i==0 else hud.WHITE)
        text(14,y+48,f"胜率 {row['win']:.1%}    出场 {row['pick']:.1%}    {row['games']:,} 局",hud.DUST,14)
    if note:
        text(12,image.height-17,note[:36],hud.GOLD,14)
    return image


class Panel:
    def __init__(self,enabled,path=SETTINGS):
        self.path=path
        self.cfg=settings(path)
        self.enabled=enabled
        self.surface=native.Overlay()
        self.marker=self.drag=None
        self.hot=self.active=False
        self.scale=1
        self.pos=(0,0)
        self.size=(0,0)
        self.pinned_plan=None
        self.route=None
        self.visible=[]
        self.session=None
        self.events=[]
        # Subclass only our own equipment window, never the game window.
        ptr=ct.c_size_t
        proc=ct.WINFUNCTYPE(ct.c_ssize_t,native.H,native.U,ptr,ct.c_ssize_t,ptr,ptr)
        lib=ct.WinDLL('comctl32')
        self.default=native.bind(lib,'DefSubclassProc',ct.c_ssize_t,native.H,native.U,ptr,ct.c_ssize_t)
        self.style=native.bind(native.user,'SetWindowLongW',native.I,native.H,native.I,native.I)
        self.proc=proc(self.event)
        if not native.bind(lib,'SetWindowSubclass',native.I,native.H,proc,ptr,ptr)(self.surface.hwnd,self.proc,1,0):
            self.surface.close()
            raise OSError('装备窗口初始化失败')

    def event(self,hwnd,msg,wp,lp,sub,data):
        if msg==0x84:  # WM_NCHITTEST: a STATIC defaults to HTTRANSPARENT.
            return 1 if self.active else -1
        if msg==0x21:  # WM_MOUSEACTIVATE
            return 3
        if self.active and msg==0x201:
            self.events.append(('press',lp&65535,(lp>>16)&65535))
            return 0
        if self.active and msg==0x20a:
            self.events.append(('zoom',5 if ct.c_short(wp>>16).value>0 else -5,0))
            return 0
        return self.default(hwnd,msg,wp,lp)

    def save(self):
        try:
            self.path.parent.mkdir(exist_ok=True,parents=True)
            tmp=self.path.with_suffix('.tmp')
            tmp.write_text(json.dumps(self.cfg),encoding='utf8')
            tmp.replace(self.path)
        except OSError:
            pass

    def interact(self,active):
        if active!=self.active:
            self.style(self.surface.hwnd,-20,0x08080088 if active else 0x080800A8)
            self.active=active

    def hide(self):
        self.interact(False)
        if self.drag:
            self.save()
        self.drag=self.marker=None
        self.events.clear()
        self.surface.hide()

    def close(self):
        self.hide()
        self.surface.close()

    def action(self,event,x,y):
        if event=='zoom':
            self.cfg['zoom']=clamp(self.cfg['zoom']+x,70,150)
        elif y/self.scale<HEADER:
            col=x/self.scale
            if col<248:
                if not self.cfg['locked']:
                    self.drag=(x,y)
            elif col<306:
                self.cfg['locked']=not self.cfg['locked']
            elif col<364:
                self.cfg['fold']=not self.cfg['fold']
            else:
                self.enabled.set(False)
        else:
            i=int((y/self.scale-HEADER)//104)
            if 0<=i<len(self.visible):
                plan=self.visible[i]
                target=tuple(plan['items'])
                self.route=None if self.route==target else target
                self.pinned_plan=plan if self.route else None
        self.save()

    def step(self,app,game,key,cards,extra=(),held=()):
        if key and self.session!=(game.handle,key,app.m['patch']):
            self.session=(game.handle,key,app.m['patch'])
            self.route=None
            self.events.clear()
        hot=all(native.key_down(k)&32768 for k in (17,18,69))
        if hot and not self.hot:
            self.enabled.set(not self.enabled.get())
        self.hot=hot
        if not key or native.foreground()!=game.handle or not self.enabled.get():
            self.hide()
            return
        alt=bool(native.key_down(18)&32768 and not native.key_down(17)&32768)
        self.interact(alt)
        for event in self.events:
            self.action(*event)
        self.events.clear()
        if not self.enabled.get():
            self.hide()
            return
        cfg=self.cfg
        if self.drag:
            if alt and native.key_down(1)&32768:
                for i,(axis,limit,start) in enumerate([('x',game.w,game.x),('y',game.h,game.y)]):
                    offset=app.r.winfo_pointerxy()[i]-start-self.drag[i]
                    cfg[axis]=clamp(offset/max(1,limit-self.size[i]),0,1)
            else:
                self.drag=None
                self.save()
        small=bool(cards or cfg['fold'])
        marker=(key,id(app.builds),small,alt,game,tuple(cfg.values()),extra,self.route,held)
        if self.marker==marker:
            self.surface.maintain(game)
            return
        self.visible=[]
        image=render(app,key,cfg,small,alt,extra,self.route,self.visible,held,self.pinned_plan)
        if not image:
            self.hide()
            return
        self.scale=min(game.w/image.width,game.h/image.height,
                       max(.8,game.h/1080)*cfg['zoom']/100)
        self.size=tuple(round(v*self.scale) for v in image.size)
        image=image.resize(self.size,Image.Resampling.LANCZOS)
        image.putalpha(image.getchannel('A').point(lambda v:v*cfg['alpha']/100))
        x=round(cfg['x']*(game.w-image.width))
        y=round(cfg['y']*(game.h-image.height))
        if cards and y<game.h*.27:
            y=game.h-image.height
        self.pos=(game.x+x,game.y+y)
        if native.foreground()==game.handle:
            self.surface.display(image,*self.pos)
            self.marker=marker
        else:
            self.hide()
