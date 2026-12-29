"""Render the same translucent HUD for the foreground game and preview."""
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
import engine, typeface

MINT = '#62eed0'
DUST = '#adbed3'
WHITE = '#f3f6fb'
GOLD = '#ffce78'
NAVY = (9,19,32,232)


@lru_cache(maxsize=36)
def font(px,bold):
    return typeface.font(px,bold)


def summary(app, key, cards):
    """Report raw rates. Highlight only complete, unambiguous offers."""
    ids = [c.key for c in cards]
    stats = app.stats.get(key,{})
    rates = [stats.get(k) for k in ids]
    if (not cards or any(c.fuzzy for c in cards) or len(set(ids))!=len(ids)
            or not all(v and v['games'] for v in rates)):
        return rates,None
    ordered = engine.order(app.h[key],{k:stats[k] for k in ids})
    return rates, ordered[0][0]


def layout(app,key,cards,width,height,*,locked=False,preview=False,message='',calibration=None,context=None,local=()):
    """Return a cropped RGBA bitmap and its x,y offset relative to the game."""
    scale = height/1080
    count = len(cards)
    hero = app.h.get(key)
    rates,best = summary(app,key,cards)
    owned,pairs,linked=context or ('',(),None)
    if linked and best:
        best=linked
    if count:
        step = (calibration.step if calibration else .342)*height
        scale = min(scale,step/335,(width-10)/(count*322))
        span = min(width-10,round(count*step))
        step = min(step,span/count)
        shift = round(calibration.offset*height) if calibration else 0
        x = min(width-span,max(0,(width-span)//2+shift))
        y = round(.045*height)
        h = round(((195 if owned else 158)+(28 if local else 0))*scale)
    else:
        span = min(width,round(.47*height))
        x = round(.018*height)
        y = round(.065*height)
        h = round(.063*height)
    image = Image.new('RGBA',(span,h))
    d = ImageDraw.Draw(image)
    def px(n):
        return round(n*scale)
    def label(x,y,text,size,color=WHITE,bold=False,anchor='lm',limit=None):
        n = max(10,px(size))
        while limit and n>9 and d.textlength(text,font=font(n,bold))>limit:
            n-=1
        d.text((int(x),px(y)),text,font=font(n,bold),fill=color,anchor=anchor)

    # Keep the hero strip compact outside of an offer.
    bar = min(span,px(835)) if count else span
    left = (span-bar)//2
    d.rounded_rectangle((left,0,left+bar-1,px(66)),px(12),fill=NAVY,outline='#405673',width=max(1,px(1)))
    d.rounded_rectangle((left+px(10),px(13),left+px(14),px(53)),px(2),fill=MINT)
    if hero:
        mode = '预览' if preview else '锁定' if locked else '同步'
        site = app.rows.get(key,[])
        title = f"{mode}   {hero['name']}     国服 {hero['win_rate']:.2%}"
        if site and site[5] is not None:
            title += f"    AK {site[5]:g}%    OP T{site[1]}"
        options = app.builds.get(key,[])
        build = ''
        if options:
            v = options[0]
            build = ('  →  ' if v['ordered'] else '  +  ').join(
                app.items.get(item,{}).get('name',item) for item in v['items'])
        secondary = message or ('已选  '+owned if owned else build) or '暂无核心出装'
    else:
        title = 'HEX   /   等待同步本局英雄'
        secondary = message or '可在助手中选中英雄并点击「锁定英雄」'
    space = min(bar-px(38),px(544) if count else bar)
    label(left+px(26),19,title,18,MINT,True,limit=space)
    label(left+px(26),45,secondary,16,DUST,limit=space)
    if count:
        hint = ('组合综合分排序' if linked else '按国服平滑胜率比较') if best else '信息不全，请核对'
        label(left+bar-px(20),20,hint,16,MINT if best else GOLD,True,'rm')
        label(left+bar-px(20),45,'Ctrl + Alt + H   显示 / 隐藏',14,DUST,False,'rm')
    for i,(card,v) in enumerate(zip(cards,rates)):
        center = span/2 + (i-(count-1)/2)*step
        half = px(157)
        l,r = round(center-half),round(center+half)
        chosen = best and best==card.key
        color = MINT if chosen else GOLD if card.fuzzy or not card.key else WHITE
        d.rounded_rectangle((l,px(78),r,h-1),px(12),fill=(8,49,49,246) if chosen else NAVY,
                            outline=MINT if chosen else '#526782',width=max(1,px(2 if chosen else 1)))
        text = app.a[card.key]['name'] if card.key else '未识别'
        mark = '推荐' if chosen else '待核对' if card.fuzzy else f'0{i+1}'
        label(l+px(15),101,mark,16,color if chosen or card.fuzzy else DUST,True)
        label(l+px(80),101,text,20,color,True,limit=px(220))
        if v and v['games']:
            label(l+px(15),135,f"{v['win_rate']:.2%}",22,color,True)
            low = '小样本  ' if v['low_sample'] or v['games']<300 else ''
            label(r-px(15),135,f"{low}{v['games']:,} 局",16,GOLD if low else DUST,False,'rm')
        else:
            label(l+px(15),135,'暂无适用数据' if card.key else '等待标题清晰',16,DUST)
        if owned:
            pair=pairs[i] if i<len(pairs) else ''
            label(l+px(15),170,('AK 双选  '+pair if pair else '暂无配对数据 · 保留单项推荐'),
                  15,GOLD if pair else DUST,limit=px(286))
        if local and i<len(local):
            label(l+px(15),201 if owned else 169,local[i] or '本机暂无同顺序记录',
                  14,MINT if local[i] else DUST,limit=px(286))
    return image,x,y
