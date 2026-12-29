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
EDIT_X,LOCK_X,FOLD_X,CLOSE_X=187,248,306,364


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


def render(app,key,cfg,small,active=False,bought=(),pin=None,visible=None,held=(),pinned_plan=None,editing=False):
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
    for x in (12,17):
        for y in (15,21,27):
            d.ellipse((x,y,x+2,y+2),fill=hud.DUST)
    name=app.h[key]['name']
    title='位置已锁' if cfg['locked'] else '拖动'
    text(28,21,name[:6]+' · '+title,hud.MINT,14)
    for left,right,label,color in (
            (EDIT_X,LOCK_X,'完成' if editing else '选装',hud.MINT if active else hud.WHITE),
            (LOCK_X,FOLD_X,'解锁' if cfg['locked'] else '锁定',hud.GOLD),
            (FOLD_X,CLOSE_X,'展开' if small else '折叠',hud.WHITE),
            (CLOSE_X,WIDTH-4,'×',hud.WHITE)):
        d.rounded_rectangle((left+2,6,right-3,35),6,fill='#214051' if editing and left==EDIT_X else '#182e45')
        d.text(((left+right)//2,20),label,font=hud.font(20 if label=='×' else 14,True),
               fill=color,anchor='mm')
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
        # Separate HWNDs: the title must receive a first click even when the
        # equipment list is transparent to a game in a different process.
        self.surface=native.Overlay()
        self.header=native.Overlay(interactive=True)
        self.editing=False
        self.header_px=HEADER
        self.offer_open=False
        self.in_offer=False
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
        subclass=native.bind(lib,'SetWindowSubclass',native.I,native.H,proc,ptr,ptr)
        for part in (self.header,self.surface):
            if not subclass(part.hwnd,self.proc,1,0):
                self.header.close()
                self.surface.close()
                raise OSError('装备窗口初始化失败')

    def event(self,hwnd,msg,wp,lp,sub,data):
        title=hwnd==self.header.hwnd
        accepts=title or self.active
        if msg==0x84:  # WM_NCHITTEST
            return 1 if accepts else -1
        if msg==0x21:  # WM_MOUSEACTIVATE: MA_NOACTIVATE, keep the click.
            return 3
        if accepts and msg in (0x201,0x203):  # down or double-click
            x,y=ct.c_short(lp).value,ct.c_short(lp>>16).value
            if title:
                self.events.append(('press',x,y))
            else:
                # Body coordinates start below the header, including at fractional DPI.
                self.events.append(('row',x,y))
            return 0
        if accepts and msg==0x20a:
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
            native.move(self.surface.hwnd,None,0,0,0,0,0x0037)  # refresh hit testing
            self.active=active

    def hide(self):
        self.editing=self.offer_open=self.in_offer=False
        self.interact(False)
        if self.drag:
            self.save()
        self.drag=self.marker=None
        self.events.clear()
        self.header.hide()
        self.surface.hide()

    def close(self):
        self.hide()
        self.header.close()
        self.surface.close()

    def action(self,event,x,y):
        if event=='zoom':
            self.cfg['zoom']=clamp(self.cfg['zoom']+x,70,150)
        elif event=='press':
            col=x/self.scale
            if col<EDIT_X:
                if not self.cfg['locked']:
                    self.drag=(x,y)
                return
            if col<LOCK_X:
                self.editing=not self.editing
                return
            if col<FOLD_X:
                self.cfg['locked']=not self.cfg['locked']
                self.drag=None
            elif col<CLOSE_X:
                if self.in_offer:
                    self.offer_open=not self.offer_open
                    return
                self.cfg['fold']=not self.cfg['fold']
            else:
                self.enabled.set(False)
                return
        else:
            i=int(y/(104*self.scale))
            if 0<=i<len(self.visible):
                plan=self.visible[i]
                target=tuple(plan['items'])
                self.route=None if self.route==target else target
                self.pinned_plan=plan if self.route else None
            return
        self.save()

    def step(self,app,game,key,cards,extra=(),held=()):
        if key and self.session!=(game.handle,key,app.m['patch']):
            self.session=(game.handle,key,app.m['patch'])
            self.route=None
            self.hide()
        hot=all(native.key_down(k)&32768 for k in (17,18,69))
        if hot and not self.hot:
            self.enabled.set(not self.enabled.get())
        self.hot=hot
        if not key or native.foreground()!=game.handle or not self.enabled.get():
            self.hide()
            return
        for event in self.events:
            self.action(*event)
        self.events.clear()
        if not self.enabled.get():
            self.hide()
            return
        if bool(cards)!=self.in_offer:
            self.offer_open=False
            self.in_offer=bool(cards)
        alt=bool(native.key_down(18)&32768 and not native.key_down(17)&32768)
        self.interact(alt or self.editing)
        cfg=self.cfg
        if self.drag:
            # Sample the end position even if down and up fell in one timer tick.
            pointer=app.r.winfo_pointerxy()
            for i,(axis,limit,start) in enumerate([('x',game.w,game.x),('y',game.h,game.y)]):
                offset=pointer[i]-start-self.drag[i]
                cfg[axis]=clamp(offset/max(1,limit-self.size[i]),0,1)
            if not native.key_down(1)&32768:
                self.drag=None
                self.save()
        small=not self.offer_open if cards else cfg['fold']
        marker=(key,id(app.builds),small,self.active,self.editing,game,cfg['zoom'],cfg['alpha'],
                cfg['locked'],extra,self.route,held)
        repaint=self.marker!=marker
        if repaint:
            self.visible=[]
            image=render(app,key,cfg,small,self.active,extra,self.route,self.visible,held,
                         self.pinned_plan,self.editing)
            if not image:
                self.hide()
                return
            self.scale=min(game.w/image.width,game.h/image.height,
                           max(.8,game.h/1080)*cfg['zoom']/100)
            self.size=tuple(round(v*self.scale) for v in image.size)
            self.header_px=round(HEADER*self.scale)
            image=image.resize(self.size,Image.Resampling.LANCZOS)
            image.putalpha(image.getchannel('A').point(lambda v:v*cfg['alpha']/100))
        w,h=self.size
        x=round(cfg['x']*(game.w-w))
        y=round(cfg['y']*(game.h-h))
        if cards and y<game.h*.27:
            y=min(game.h-h,round(game.h*.27))
        pos=(game.x+x,game.y+y)
        if native.foreground()!=game.handle:
            self.hide()
            return
        if repaint:
            self.surface.display(image.crop((0,self.header_px,w,h)),pos[0],pos[1]+self.header_px)
            self.header.display(image.crop((0,0,w,self.header_px)),*pos)
            self.marker=marker
        elif pos!=self.pos:
            self.surface.reposition(pos[0],pos[1]+self.header_px)
            self.header.reposition(*pos)
        else:
            self.surface.maintain(game)
            self.header.maintain(game)
        self.pos=pos
