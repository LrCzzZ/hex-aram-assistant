import tkinter as tk
from tkinter import ttk,messagebox
import threading,json,webbrowser,sys
import native, typeface
native.enable_dpi()
import engine,sites
from engine import DATA
APP_TITLE = '海克斯大乱斗助手'
APP_ICON = engine.ROOT / 'branding' / 'HexAssistant.ico'
if __name__=='__main__':
    if "--self-test" not in sys.argv and native.activate_existing(APP_TITLE):
        raise SystemExit(0)
    engine.initialize()
B,P,F,D,G,Y='#0b1525','#16263d','#eef5ff','#a4b9d4','#53e5cf','#ffd17b'
aliases=dict(x.split(':') for x in '11:剑圣 10:天使 103:狐狸 104:男枪 105:小鱼人 106:狗熊 107:狮子狗 111:泰坦 113:猪妹 114:剑姬 115:炸弹人 12:牛头 120:人马 121:螳螂 122:诺手 127:冰女 131:皎月 136:龙王 15:轮子妈 157:快乐风男托儿索 16:奶妈 161:大眼 164:青钢影 18:小炮 19:狼人 20:雪人 21:女枪mf 22:寒冰 23:蛮王 234:破败王 236:奥巴马 24:武器 26:时光 266:剑魔 268:沙皇 27:炼金 28:寡妇 29:老鼠 30:死歌 31:大虫子 33:龙龟 34:冰鸟 35:小丑 350:猫咪 37:琴女 39:刀妹 4:卡牌 40:风女 41:船长 42:飞机 429:滑板鞋 43:扇子妈 44:宝石 45:小法 48:巨魔 50:乌鸦 51:女警 53:机器人 54:石头人 56:梦魇 57:大树 58:鳄鱼 59:皇子 60:蜘蛛 61:发条 62:猴子 63:火男 64:瞎子盲僧 67:vn 69:蛇女 7:妖姬 74:大头 75:狗头 76:豹女 79:酒桶 8:吸血鬼 81:ez 82:铁男 89:日女 9:稻草人 90:蚂蚱 901:小火龙 91:男刀 96:大嘴 99:光辉'.split())
typeface.prepare()
r=tk.Tk()
r.tk.call('tk','scaling',min(float(r.tk.call('tk','scaling')),1.5))
r.title(APP_TITLE)
r.iconbitmap(default=str(APP_ICON))
r.configure(bg=B,padx=12,pady=8)
r.option_add('*Font','{'+typeface.FAMILY+'} 10')
st=ttk.Style()
st.configure('.',font=(typeface.FAMILY,10))
st.theme_use('clam')
st.configure('Treeview',background=P,fieldbackground=P,foreground=F,rowheight=30,borderwidth=0)
st.configure('Treeview.Heading',background='#263953',foreground=D,relief='flat')
st.map('Treeview',background=[('selected','#24566b')],foreground=[('selected','white')])
def box(p,side='top',grow=False):
    f=tk.Frame(p,bg=B)
    f.pack(side=side,fill='both' if grow else 'x',expand=grow)
    return f
def label(p,s='',color=F,size=10):
    w=tk.Label(p,text=s,bg=B,fg=color,anchor='w',justify='left',font=(typeface.FAMILY,size))
    w.pack(side='left',pady=3)
    return w
def btn(p,s,fn):
    w=tk.Button(p,text=s,command=fn,bg=P,fg=F,activebackground=G,bd=0,padx=8,pady=4,cursor='hand2')
    w.pack(side='left',padx=2,pady=4)
    return w
def search(p,var):
    w=tk.Entry(p,textvariable=var,bg=P,fg=F,insertbackground=G,relief='flat',width=12)
    w.pack(side='left',expand=True,fill='x',ipady=6,padx=5)
    btn(p,'清空',lambda:var.set(''))
    return w
def table(p,cols):
    f=box(p,grow=True)
    t=ttk.Treeview(f,columns=list(cols),show='headings',selectmode='browse',height=6)
    bar=ttk.Scrollbar(f,command=t.yview)
    t.configure(yscrollcommand=bar.set)
    bar.pack(side='right',fill='y')
    t.pack(fill='both',expand=True)
    for c,width in cols.items():
        t.heading(c,text=c)
        t.column(c,width=width,anchor='w' if width>=100 else 'center')
    for k,v in zip(['银色','金色','棱彩','已选'],[D,Y,'#ccaaff',G]):t.tag_configure(k,foreground=v)
    return t
def load():
    global m,h,a,stats,builds,items,web,rows,current
    m,h,a,stats,builds,items=engine.read()
    web=json.loads((DATA/'sites.json').read_bytes())
    rows=web['rows']
    current=None
    info.config(text=f"国服常规 {m['patch']} · {m['matches']:,} 局 · {m['snapshot_at'][:10]}     ARAMKit {web['ak'][0]} · {web['ak'][2]} 局 · {web['ak'][1]}")
    note.config(text=f"OP.GG 全球 {web['op']} 显示梯队 / 排名，Brawl {web['br']} 为独立模式分组")
    heroes()
def heroes(*_):
    q=hq.get().strip().lower()
    ht.delete(*ht.get_children())
    def key(i):
        v=rows.get(i,[None]*6)
        return [h[i]['rank'],v[4],v[2],v[3]][sort] or 999
    for i in sorted(h,key=key):
        x=h[i]
        k,t,n,b,rank,rate=rows.get(i,[None]*6)
        if q in (x['name']+x['title']+aliases.get(i,'')+(k or '')).lower() or q==i:
            ht.insert('','end',i,values=(x['name'],f"{x['win_rate']:.2%}",f'{rate}%' if rate else '—',f'T{t} / {n}' if n else '—',b or '—'))
    if ht.get_children():
        first=ht.get_children()[0]
        ht.selection_set(first)
        ht.focus(first)
        ht.see(first)
    choose()
def choose(*_):
    global current
    i=next(iter(ht.selection()),'')
    if i==current:return
    current=i
    picks.clear()
    aq.set('')
    compare()
    for w in details.values():w.config(text='')
    if not i:
        head.config(text='未找到英雄')
        equipment.config(text='')
        return
    x=h[i]
    head.config(text=f"{x['name']}   {x['win_rate']:.2%}   ·   国服第 {x['rank']} 名   ·   {x['games']:,} 局")
    lines=[]
    for j,v in enumerate(builds.get(i,[]),1):
        names=(' → ' if v['ordered'] else ' + ').join(items.get(k,{}).get('name',k) for k in v['items'])
        lines.append(f"{j}   {names}    {v['win']:.1%}   {v['games']:,} 局")
    equipment.config(text='\n'.join(lines) or '暂无装备数据')
    for src in details:fetch(src,False)
def draw(*_):
    global ranked
    at.delete(*at.get_children())
    if not current:return
    ranked=engine.order(h[current],stats[current])
    for k,score in ranked:
        v=stats[current][k]
        name=a[k]['name']
        grade={'silver':'银色','gold':'金色','prismatic':'棱彩'}[a[k]['rarity']]
        if tier not in ('全部',grade) or aq.get().strip().lower() not in name.lower():continue
        mark='*' if v['low_sample'] or v['games']<300 else ''
        at.insert('','end',k,values=(('✓ ' if k in picks else '  ')+name,grade,f'{score:.2%}',f"{v['win_rate']:.2%}",f"{v['games']:,}{mark}"),tags=('已选' if k in picks else grade,))
    at.yview_moveto(0)
    count.config(text=f'{len(at.get_children())} 项')
def add(k):
    if k in picks:picks.remove(k)
    elif not k:picks.clear()
    elif len(picks)<4:picks.append(k)
    else:
        tip.config(text='已选满，双击已选项移除或点重选')
        return
    aq.set('')
    compare()
    ae.focus_set()
def compare():
    result=[a[k]['name'] for k,s in ranked if k in picks]
    tip.config(text=('优先选  '+'  >  '.join(result)) if result else '双击或搜索后回车，对比 3 或 4 项')
def fetch(src,online=True):
    i=current
    if not i or i not in rows:return
    k=rows[i][0]
    ak=src=='AK'
    path=DATA/(src+k+(web['ak'][0] if ak else web['op'])+'.json')
    w=details[src]
    if not online:
        if path.exists():w.config(text='\n'.join(json.loads(path.read_bytes())))
        else:w.config(text='点击左侧按钮读取该英雄的出装和海克斯')
        return
    if w['text']=='正在读取…':return
    w.config(text='正在读取…')
    def run():
        try:
            url=sites.AK+'/'+k if ak else sites.OP+'/'+k+'/build'
            data=sites.detail(sites.download(url),src)
            sites.save(data,path.name)
            msg='\n'.join(data)
        except Exception:msg='读取失败，可重试或打开原站'
        r.after(0,lambda:w.config(text=msg) if current==i else None)
    threading.Thread(target=run,daemon=True).start()
def refresh():
    sync.config(state='disabled',text='更新中…')
    def run():
        messages=[]
        try:
            sites.save(sites.parse(*(sites.download(u) for u in (sites.AK,sites.OP,sites.BR))),'sites.json')
            messages.append('网站榜单已更新')
        except Exception:messages.append('网站榜单更新失败，保留原榜单')
        try:messages.append(engine.update())
        except Exception:messages.append('国服数据更新失败，保留原数据')
        r.after(0,lambda:finish(messages))
    def finish(messages):
        sync.config(state='normal',text='更新榜单')
        load()
        messagebox.showinfo('更新','\n'.join(messages))
    threading.Thread(target=run,daemon=True).start()
def pin():
    on=not r.attributes('-topmost')
    r.attributes('-topmost',on)
    topbtn.config(fg=G if on else F,text='取消置顶' if on else '置顶')
def filter_by(key):
    global tier
    tier=key
    for k,w in tabs.items():w.config(fg=G if k==tier else D)
    draw()
def sort_by(j):
    global sort
    sort=j
    heroes()
def visit(src):
    k=rows.get(current,[''])[0]
    webbrowser.open((sites.AK+'/'+k) if src=='AK' else (sites.OP+'/'+k+'/build' if k else sites.OP))
tier='全部'
ranked=[]
picks=[]
sort=0
hq,aq=tk.StringVar(),tk.StringVar()
top=box(r)
from PIL import Image, ImageTk
with Image.open(APP_ICON) as icon:
    app_mark = ImageTk.PhotoImage(icon.ico.getimage((32,32)))
tk.Label(top, image=app_mark, bg=B).pack(side='left', padx=(0,6))
label(top,'海克斯大乱斗    ',G,15)
info=label(top,'',D,9)
topbtn=btn(top,'置顶',pin)
sync=btn(top,'更新榜单',refresh)
if __name__=='__main__':
    from live import Live
    live=Live(sys.modules[__name__])
bottom=box(r,'bottom')
btn(bottom,'国服数据 ↗',lambda:webbrowser.open('https://github.com/czgreat/aramhex-data'))
btn(bottom,'Brawl ↗',lambda:webbrowser.open(sites.BR))
label(bottom,'CC BY-NC 4.0   ·   国服按终局持有统计，* 小样本。推荐分以英雄胜率平滑 300 局，出装胜率受成装时机影响。',D,9)
body=box(r,grow=True)
left=box(body,'left',True)
tk.Frame(body,width=12,bg=B).pack(side='left')
right=box(body,'left',True)
line=box(left)
label(line,'英雄榜',G,12)
he=search(line,hq)
label(box(left),'搜名字、称号或昵称  ·  点表头排序',D,9)
ht=table(left,{'英雄':102,'国服':69,'ARAMKit':82,'OP.GG':80,'Brawl':60})
for j,c in enumerate(ht['columns'][1:]):ht.heading(c,command=lambda j=j:sort_by(j))
note=label(box(left),'',D,9)
label(box(left),'国服  /  核心三件套',Y,11)
equipment=label(box(left),'',F,9)
equipment.config(wraplength=410)
head=label(box(right),'',G,13)
line=box(right)
tabs={k:btn(line,k,lambda k=k:filter_by(k)) for k in ['全部','银色','金色','棱彩']}
count=label(line,'',D,9)
ae=search(line,aq)
at=table(right,{'国服海克斯':180,'品质':54,'推荐分':75,'胜率':72,'样本':90})
line=box(right)
btn(line,'重选',lambda:add(''))
tip=label(line,'',Y)
tip.config(wraplength=415)
details={}
for src,name in [('AK','ARAMKit'),('OP','OP.GG')]:
    line=box(right)
    btn(line,name,lambda src=src:fetch(src))
    btn(line,'↗',lambda src=src:visit(src))
    details[src]=label(line,'',F,9)
    details[src].config(wraplength=365)
ht.bind('<<TreeviewSelect>>',choose)
at.bind('<Double-1>',lambda e:add(at.identify_row(e.y)) if at.identify_row(e.y) else None)
ae.bind('<Return>',lambda e:add(at.get_children()[0]) if at.get_children() else None)
he.bind('<Return>',lambda e:ae.focus_set())
hq.trace_add('write',heroes)
aq.trace_add('write',draw)
load()
filter_by('全部')
he.focus_set()
r.update_idletasks()
r.geometry(f'{min(r.winfo_screenwidth()-40,max(1010,r.winfo_reqwidth()))}x{min(r.winfo_screenheight()-95,730)}')
if __name__=='__main__':
    if '--self-test' in sys.argv:
        r.withdraw()
        from verify_share import run
        try:
            passed=run(sys.modules[__name__])
        except Exception:
            passed=False
        finally:
            live.close()
        raise SystemExit(0 if passed else 2)
    r.mainloop()
