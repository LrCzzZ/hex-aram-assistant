"""Local on-demand OCR, game tracking and HUD lifecycle. UI updates run on Tk."""
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog
from PIL import Image, ImageDraw, ImageFont, ImageTk

import calibrate
import combos
import hud
import native, typeface
import picks
import vision


def demo_band(augments, stats):
    # Synthetic typography, passed through the actual local recognizer.
    ids = [k for k in ('3081','3173','3132','1077','1006','1048') if k in stats]
    ids.extend(k for k in stats if k not in ids and 4<=len(augments[k]['name'])<=6)
    image = Image.new('RGB',(1920,1080),'#101522')
    brush = ImageDraw.Draw(image)
    for n,k in enumerate(ids[:3]):
        brush.text((960+(n-1)*.342*1080,443),augments[k]['name'],
                   font=typeface.font(26,True),anchor='mm',fill='#f5e5be')
    return image


class Live:
    def __init__(self,app):
        self.app,self.root = app,app.r
        self.hud = native.Overlay()
        self.reader = vision.Reader()
        self.enabled = tk.BooleanVar(value=True)
        self.auto_record=tk.BooleanVar(value=True)
        self.pair_rank=tk.BooleanVar(value=False)
        self.ledger=combos.Records()
        self.pair_enabled=tk.BooleanVar(value=True)
        self.gray = tk.BooleanVar(value=True)
        self.pick_enabled = tk.BooleanVar(value=True)
        self.only_cards = tk.BooleanVar(value=False)
        self.locked = None
        self.hidden = False
        self.hot = False
        self.game = None
        self.client = None
        self.options = self.prior_options = ()
        self.fullscreen = False
        self.next_layer_check = 0
        self.demo_window = None
        self.preview_game = None
        self.auto = None
        self.next_probe = self.next_scan = 0
        self.preview_until = 0
        self.scheduled = None
        self.cards = self.previous = ()
        self.last_draw = None
        self.epoch = 0
        self.tasks, self.results = queue.Queue(), queue.Queue()
        self.busy = False
        self.layout = calibrate.read()
        self.last_status = ''
        self.error = ''
        self.status = tk.StringVar(value='就绪')
        import inventory
        import history
        self.history=history.History()
        self.poller=inventory.Poller()
        self.clock=None
        self.synergy_enabled=tk.BooleanVar(value=True)
        self.inventory_enabled=tk.BooleanVar(value=True)
        self.gear_enabled=tk.BooleanVar(value=True)
        self.panel=None
        self.build_controls()
        self.worker = threading.Thread(target=self.work,daemon=True)
        self.worker.start()
        self.root.protocol('WM_DELETE_WINDOW',self.close)
        self.timer = self.root.after(75,self.tick)

    def build_controls(self):
        a = self.app
        selection = a.box(self.root)
        tk.Checkbutton(selection,text='选人胜率',variable=self.pick_enabled,bg=a.B,fg=a.G,
                       selectcolor=a.P,activebackground=a.B,activeforeground=a.F,
                       command=self.reset).pack(side='left',padx=2)
        a.btn(selection,'选人预览',lambda:self.show_choices(False))
        a.btn(selection,'选人截图',lambda:self.show_choices(True))
        tk.Checkbutton(selection,text='灰色头像',variable=self.gray,bg=a.B,fg=a.G,
                       selectcolor=a.P,command=self.reset).pack(side='left')
        a.label(selection,'   绿色首选 · 金色等待解锁',a.D,9)
        line = a.box(self.root)
        for title,var in [('局内悬浮',self.enabled),('仅选牌时显示',self.only_cards)]:
            tk.Checkbutton(line,text=title,variable=var,bg=a.B,fg=a.G,
                           selectcolor=a.P,activebackground=a.B,activeforeground=a.F,
                           command=self.reset).pack(side='left',padx=2)
        self.lockbtn = a.btn(line,'锁定英雄',self.lock)
        a.btn(line,'识别截图',self.import_file)
        a.btn(line,'校准',lambda:calibrate.open_dialog(self))
        a.btn(line,'悬浮预览',self.preview)
        a.btn(line,'全屏预览',lambda:self.preview(True))
        a.label(line,'   Ctrl + Alt + H   显隐',a.D,9)
        extra=self.extra=a.box(self.root)
        tk.Checkbutton(extra,text='组合胜率',variable=self.pair_enabled,bg=a.B,fg=a.G,
                       selectcolor=a.P,command=self.reset).pack(side='left')
        for name,var in [('推测已选',self.auto_record),('组合排序',self.pair_rank)]:
            tk.Checkbutton(extra,text=name,variable=var,bg=a.B,fg=a.G,
                           selectcolor=a.P,command=self.reset).pack(side='left')
        self.record_label=a.label(extra,'Ctrl+Alt+1~4 记录已选 · 0 撤销',a.D,9)
        self.record_label.configure(width=29)
        tk.Checkbutton(extra,text='装备窗',variable=self.gear_enabled,bg=a.B,fg=a.G,
                       selectcolor=a.P).pack(side='left')
        tk.Checkbutton(extra,text='已购',variable=self.inventory_enabled,bg=a.B,fg=a.G,
                       selectcolor=a.P).pack(side='left')
        tk.Checkbutton(extra,text='联动',variable=self.synergy_enabled,bg=a.B,fg=a.G,
                       selectcolor=a.P).pack(side='left')
        a.btn(extra,'装备设置',self.panel_settings)
        from history import dialog
        a.btn(extra,'本机战绩',lambda:dialog(self))
        a.btn(extra,'经典模式',self.classic)
        self.state = a.label(selection,'',a.Y,9)
        self.state.configure(textvariable=self.status)
        self.set_status('等待选人或对局')

    def classic(self):
        for feature in (self.gray,self.pair_enabled,self.pair_rank,self.auto_record,
                        self.gear_enabled,self.inventory_enabled,self.synergy_enabled):
            feature.set(False)
        # Pause the ledger without clearing choices for the same active match.
        self.history.toggle(False)
        self.reset()
        self.record_label.configure(text='已停用增强功能')

    def panel_settings(self):
        import gear
        if not self.panel:
            self.panel=gear.Panel(self.gear_enabled)
        panel=self.panel
        dialog=tk.Toplevel(self.root)
        dialog.title('装备窗 · Ctrl+Alt+E 显隐')
        if self.app.current:
            image=gear.render(self.app,self.app.current,panel.cfg,False)
            if image:
                dialog.photo=ImageTk.PhotoImage(image)
                tk.Label(dialog,image=dialog.photo,bg=self.app.B).pack()
        self.app.label(self.app.box(dialog),'直接拖动标题栏 · 点「选装」再点装备行锁定路线',self.app.D,9)
        dialog.configure(bg=self.app.B,padx=14,pady=8)
        for label,name,lo,hi in [('大小 %','zoom',70,150),('透明度 %','alpha',30,100)]:
            scale=tk.Scale(dialog,label=label,orient='horizontal',length=320,from_=lo,to=hi)
            scale.set(panel.cfg[name])
            scale.configure(command=lambda s,k=name:panel.cfg.update({k:int(s)}))
            scale.pack(pady=5)
        def done(reset=False):
            if reset:
                panel.cfg=gear.DEFAULT.copy()
            panel.save()
            dialog.destroy()
        self.app.btn(dialog,'重置位置与外观',lambda:done(True))
        self.app.btn(dialog,'保存',done)
        dialog.protocol('WM_DELETE_WINDOW',done)

    def panel_step(self,game,hero,bought):
        try:
            if not self.panel:
                import gear
                self.panel=gear.Panel(self.gear_enabled)
            held=()
            if (self.synergy_enabled.get() and self.pair_enabled.get()
                    and self.ledger.session==(game.handle,(self.app.m['patch'],hero))):
                held=tuple(k for k in self.ledger.owned if k not in self.ledger.inferred)
            self.panel.step(self.app,game,hero,self.cards,bought,held)
        except Exception:
            if self.panel:
                self.panel.hide()
            self.gear_enabled.set(False)

    def set_status(self,text):
        if self.last_status!=text:
            self.status.set('   '+text)
            self.last_status = text

    def reset(self):
        self.ledger.guess=None
        self.ledger.offer=()
        self.epoch += 1
        self.scheduled = None
        self.preview_game = None
        self.hidden = False
        self.preview_until = self.next_scan = self.next_probe = 0
        self.last_draw = None
        self.cards = self.previous = ()
        self.options = self.prior_options = ()
        self.error = ''
        if self.panel:
            self.panel.hide()
        self.hud.hide()
        if self.demo_window:
            self.demo_window.destroy()
            self.demo_window = None
        self.set_status({(True,True):'等待选人或对局',(True,False):'等待选人',
                         (False,True):'等待对局窗口',(False,False):'悬浮已关闭'}
                        [self.pick_enabled.get(),self.enabled.get()])

    def show_choices(self,from_file):
        path=None
        if from_file:
            path=filedialog.askopenfilename(parent=self.root,title='选择完整选人窗口截图',
                                            filetypes=[('选人截图','*.png *.jpg *.jpeg *.bmp *.webp')])
            if not path:
                return
        self.reset()
        self.scheduled=('pick_preview',path)
        self.set_status('识别英雄中…')

    def show_choices_result(self,result):
        choices,image=result
        if not choices:
            self.set_status('未识别，请用完整选人窗口截图')
            return
        a=self.app
        leader=picks.best(choices,a.h)
        waiting=leader is None
        leader=leader or choices[0]
        hero=a.h[leader.key]
        title='等待' if waiting else '保留' if leader.kind=='self' else '首选'
        self.set_status(f"{title} {hero['name']}  {hero['win_rate']:.2%}")
        self.demo_window=window=tk.Toplevel(self.root)
        window.title('选人胜率 · 国服海克斯大乱斗')
        window.transient(self.root)
        window.configure(bg=a.B,padx=12,pady=10)
        window.protocol('WM_DELETE_WINDOW',self.reset)
        window.bind('<Escape>',lambda _:self.reset())
        line=a.box(window)
        a.label(line,f"{title}   {hero['name']}   {hero['win_rate']:.2%}     ",a.G,13)
        a.label(line,'按已识别英雄的国服胜率比较    ·    Esc 关闭',a.D,10)
        image.thumbnail((max(640,self.root.winfo_screenwidth()-100),
                         max(360,self.root.winfo_screenheight()-230)),Image.Resampling.LANCZOS)
        window.photo=ImageTk.PhotoImage(image)
        tk.Label(window,image=window.photo,bg=a.B).pack()
        names='    '.join(f"{a.h[c.key]['name']} {a.h[c.key]['win_rate']:.1%}" for c in choices)
        tk.Label(window,text=names,wraplength=image.width,fg=a.F,bg=a.B).pack(pady=8)
        window.update_idletasks()
        window.geometry(f'+{max(0,(window.winfo_screenwidth()-window.winfo_reqwidth())//2)}'
                        f'+{max(0,(window.winfo_screenheight()-window.winfo_reqheight())//2)}')
        window.focus_set()

    def lock(self):
        if not self.locked and not self.app.current:
            self.set_status('请先选中英雄')
            return
        self.locked = None if self.locked else self.app.current
        self.lockbtn.config(text=('解锁 · '+self.app.h[self.locked]['name']) if self.locked else '锁定英雄',
                            fg=self.app.Y if self.locked else self.app.F)
        self.auto = None
        self.reset()

    def preview(self,fullscreen=False):
        if self.preview_until:
            self.reset()
            return
        if not self.app.current:
            self.set_status('请先选中英雄')
            return
        self.reset()
        self.scheduled = ('full' if fullscreen else 'demo',None)
        self.set_status('本地 OCR 演示中…')

    def import_file(self):
        if not self.app.current:
            self.set_status('请先选中英雄')
            return
        path = filedialog.askopenfilename(parent=self.root,title='选择完整的对局截图',
               filetypes=calibrate.FORMATS)
        if path:
            self.reset()
            self.scheduled = ('file',path)
            self.set_status('分析截图中…')

    def work(self):
        try:
            names,source = None,None
            picker=picks.Reader(self.reader)
            memory_epoch=None
            while True:
                job = self.tasks.get()
                if job is None:
                    return
                epoch,kind,arg,hero,heroes,augs,stats,rows,layout,gray = job
                result,error = None,''
                try:
                    if kind=='player':
                        result = vision.current_player(heroes,rows)
                    elif kind=='pick':
                        if epoch!=memory_epoch:
                            memory=picks.SlotMemory()
                            memory_epoch=epoch
                        result=picker.scan(lambda box:native.capture(arg,box),arg.w,arg.h,heroes,gray,memory if gray else None)
                    elif kind=='pick_preview':
                        if arg:
                            with Image.open(arg) as file:
                                frame=file.convert('RGB')
                        else:
                            frame=picks.example()
                        options=picker.scan(frame.crop,*frame.size,heroes,gray)
                        if options and arg:
                            layer,x,y=picks.overlay(heroes,options,*frame.size)
                            frame.paste(layer,(x,y),layer)
                        elif options:
                            frame=picks.preview_strip(heroes,options)
                        result=options,frame
                    else:
                        if source is not augs:
                            source,names = augs,vision.Names(augs)
                        if kind=='file':
                            with Image.open(arg) as frame:
                                result = self.reader.screenshot(frame,names,layout)
                        elif kind in ('demo','full'):
                            result = self.reader.screenshot(demo_band(augs,stats[hero]),names)
                        elif kind=='scan':
                            img = native.capture(arg,layout.box(arg.w,arg.h))
                            result = self.reader.scan(img,arg.h,names,layout) if img else ()
                except Exception as e:
                    memory_epoch=None
                    error = str(e) if isinstance(e,(ValueError,RuntimeError)) else '识别失败 · '+type(e).__name__
                    error = error[:40]
                self.results.put((epoch,kind,hero,result,error))
        finally:
            self.reader.close()

    def send(self,kind,arg):
        a = self.app
        self.busy = True
        self.tasks.put((self.epoch,kind,arg,a.current,a.h,a.a,a.stats,a.rows,self.layout,self.gray.get()))

    def apply(self,now):
        try:
            epoch,kind,key,data,error = self.results.get_nowait()
        except queue.Empty:
            return
        self.busy = False
        if self.epoch!=epoch:
            return
        if error:
            self.set_status(error)
            if kind=='pick':
                self.options=self.prior_options=()
                self.next_scan=now+1
                self.error=error
            if kind=='player':
                self.next_probe = now+4
            if kind=='scan':
                self.cards = self.previous = ()
                self.next_scan = now+4
                self.error = error
            return
        if kind=='pick_preview':
            self.show_choices_result(data)
            return
        if kind=='pick':
            self.error=''
            self.options=picks.stable(self.prior_options,data)
            self.next_scan=now+(.10 if data!=self.prior_options else .26 if data else .48)
            self.prior_options=data
            return
        if kind=='player':
            self.auto = data
            self.next_probe = now+(20 if data else 3)
            if data and data!=self.app.current:
                self.app.hq.set(self.app.h[data]['name'])
                if self.app.ht.exists(data):
                    self.app.ht.selection_set(data)
                    self.app.ht.see(data)
                    self.app.choose()
            return
        if kind=='scan':
            self.error = ''
            # Hide on the first miss. Require two matching frames before publication.
            if self.auto_record.get() and self.pair_enabled.get():
                self.ledger.observe(data,now)
            self.cards = data if data==self.previous else ()
            self.previous = data
            self.next_scan = now+(.45 if self.cards or not data else .12)
            return
        if key!=self.app.current:
            self.set_status('英雄已改变，请重试')
            return
        if not data:
            if kind=='file':
                self.app.add('')
            self.set_status('未识别，请尝试校准')
            return
        if kind=='file':
            a = self.app
            a.picks[:] = [c.key for c in data if c.key and not c.fuzzy and c.key in a.stats[key]]
            a.aq.set('')
            a.filter_by('全部')
            _,best = hud.summary(a,key,data)
            if best:
                a.compare()
            else:
                a.tip.config(text='部分标题或数据待核对，请手动补选')
        self.show_preview(now,key,data,kind)

    def show_preview(self,now,key,data,kind):
        if kind=='full':
            try:
                self.show_fullscreen(key,data)
            except Exception:
                self.reset()
                raise
            self.preview_until = now+30
            self.set_status('全屏预览 · 可拖动装备窗 · Esc 退出')
            return
        w = self.root.winfo_width()
        h = max(550,min(int(w*.9/(len(data)*.342)),self.root.winfo_height()+160))
        image,x,y = hud.layout(self.app,key,data,w,h,preview=True)
        self.hud.display(image,self.root.winfo_rootx()+x,self.root.winfo_rooty()+85)
        self.preview_until = now+8
        self.set_status(('演示识别' if kind=='demo' else '截图识别')+
                        f" {sum(bool(c.key) for c in data)}/{len(data)} · 8 秒后隐藏")

    def show_fullscreen(self,key,data):
        """Opt-in preview on the monitor hosting the assistant, no game required."""
        x,y,w,h = native.monitor_bounds(self.root.winfo_id())
        self.demo_window = window = tk.Toplevel(self.root)
        window.withdraw()
        window.overrideredirect(True)
        window.geometry(f'{w}x{h}+0+0')
        canvas = tk.Canvas(window,bg='#09111e',highlightthickness=0)
        canvas.pack(fill='both',expand=True)
        def text(cx,cy,caption,color,size):
            canvas.create_text(cx,h*cy,text=caption,fill=color,
                               font=(typeface.FAMILY,-max(12,round(h*size))))
        for i,card in enumerate(data):
            cx = w/2+(i-(len(data)-1)/2)*h*.342
            cw = .145*h
            canvas.create_rectangle(cx-cw,h*.32,cx+cw,h*.57,fill='#111f34',outline='#354f68',width=2)
            text(cx,.36,f'0{i+1}',hud.DUST,.016)
            text(cx,.41,self.app.a[card.key]['name'] if card.key else '未识别',hud.GOLD,.023)
            canvas.create_line(cx-cw*.45,h*.475,cx+cw*.45,h*.475,fill='#385975',width=2)
            text(cx,.52,'示例选项',hud.DUST,.016)
        text(w/2,.70,f'无边框全屏预览   ·   {w} × {h}',hud.MINT,.025)
        text(w/2,.76,'直接拖动装备窗标题栏 · 点「选装」后选路线 · Esc 退出 · 30 秒后关闭',hud.DUST,.017)
        window.bind('<Escape>',lambda e:self.reset())
        window.bind('<Button-1>',lambda e:self.reset())
        window.protocol('WM_DELETE_WINDOW',self.reset)
        window.update_idletasks()
        window.deiconify()
        window.update_idletasks()
        hwnd = int(str(window.wm_frame()),0)
        if not native.move(hwnd,-1,x,y,w,h,0x0040):
            raise OSError('无法创建全屏预览')
        window.focus_set()
        self.preview_game=native.Window(hwnd,x,y,w,h)
        image,dx,dy=hud.layout(self.app,key,data,w,h,preview=True)
        self.hud.display(image,x+dx,y+dy)

    def tick(self):
        try:
            self.step(time.monotonic())
        except Exception as exc:
            self.hud.hide()
            if self.panel:
                self.panel.hide()
            self.set_status('暂停显示 · '+type(exc).__name__)
            self.last_draw = None
        if self.panel and self.panel.drag:
            delay=15
        elif self.cards or (self.panel and (self.panel.active or self.panel.header.visible)):
            delay=30
        elif self.game or self.busy or self.preview_until:
            delay=90
        else:
            delay=300
        self.timer = self.root.after(delay,self.tick)

    def step(self,now):
        game = native.active_game() if self.enabled.get() else None
        client=native.active_client() if self.pick_enabled.get() and not game else None
        if game!=self.game or client!=self.client:
            self.game = game
            self.client = client
            self.fullscreen = bool(game and native.covers_monitor(game))
            self.next_layer_check = 0
            self.auto = None
            hidden = self.hidden
            self.reset()
            self.hidden = hidden
        self.apply(now)
        if self.scheduled and not self.busy:
            self.send(*self.scheduled)
            self.scheduled = None
        if self.preview_until:
            if now>=self.preview_until or self.root.state()!='normal' or self.root.focus_displayof() is None:
                self.reset()
            elif self.preview_game:
                self.panel_step(self.preview_game,self.app.current,())
            return
        if not (game or client):
            return
        hot = all(native.key_down(k)&0x8000 for k in (0x11,0x12,0x48))
        if hot and not self.hot:
            hide = not self.hidden
            self.reset()
            self.hidden = hide
        self.hot = hot
        if self.hidden:
            self.set_status('已隐藏 · Ctrl + Alt + H 恢复')
            return
        if client:
            self.selection_step(client,now)
            return
        if not self.busy:
            if not self.locked and now>=self.next_probe:
                self.send('player',None)
            elif now>=self.next_scan:
                self.send('scan',game)
        hero = self.locked or self.auto
        snapshot=None
        if hero and ((self.gear_enabled.get() and self.inventory_enabled.get())
                     or self.pair_enabled.get()):
            try:
                snapshot=self.poller.poll(self.app,game,hero,now)
                if snapshot:
                    if self.clock and snapshot.seconds+5<self.clock:
                        self.ledger.enter(None)
                        self.history.enter(None)
                        if self.panel:
                            self.panel.route=None
                    self.clock=snapshot.seconds
            except Exception:
                snapshot=None
        context=None
        if hero and self.pair_enabled.get():
            try:
                context=self.ledger.update(self.app,game,hero,self.cards,now)
                if not self.pair_rank.get():
                    context=(*context[:2],None)
                down=bool(native.key_down(1)&0x8000)
                if down and not self.ledger.mouse and self.auto_record.get() and self.cards:
                    self.ledger.click(self.root.winfo_pointerxy(),game,self.layout,self.cards,now)
                self.ledger.mouse=down
                self.record_label.configure(text=('已选 '+context[0][:12]+' · 0 撤销' if context[0]
                                             else 'Ctrl+Alt+1~4 记录已选 · 0 撤销'))
            except Exception:
                self.record_label.configure(text='组合暂停 · 使用单项推荐')
        mode = '全屏' if self.fullscreen else '窗口'
        self.set_status(self.error or mode+' · '+(self.app.h[hero]['name'] if hero else '等待同步或手动锁定'))
        local=()
        if context and self.history.enabled and not self.history.error:
            try:
                self.history.sync(self.ledger,snapshot.outcome if snapshot else '')
                local=self.history.details(self.ledger,self.cards)
            except Exception:
                self.history.error='保存失败 · 请检查本机数据库后重新开启'
        self.panel_step(game,hero,snapshot.items if snapshot and self.inventory_enabled.get() else ())
        if self.only_cards.get() and not self.cards:
            self.hud.hide()
            self.last_draw = None
            return
        marker = (game,hero,self.cards,self.error,id(self.app.h),context,local)
        if marker!=self.last_draw:
            image,x,y = hud.layout(self.app,hero,self.cards,game.w,game.h,
                                   locked=bool(self.locked),message=self.error,calibration=self.layout,context=context,local=local)
            if native.foreground()==game.handle:
                self.hud.display(image,game.x+x,game.y+y)
                self.last_draw = marker
        elif self.fullscreen and now>=self.next_layer_check:
            self.next_layer_check = now+.5
            self.hud.maintain(game)

    def selection_step(self,client,now):
        if not self.busy and now>=self.next_scan:
            self.send('pick',client)
        a=self.app
        leader=picks.best(self.options,a.h)
        if not self.options:
            self.hud.hide()
            self.last_draw=None
            self.set_status(self.error or '客户端已连接 · 等待可选英雄')
            return
        waiting=leader is None
        leader=leader or self.options[0]
        hero=a.h[leader.key]
        label='等待' if waiting else '保留' if leader.kind=='self' else '首选'
        self.set_status(f"{label} {hero['name']}  {hero['win_rate']:.2%}")
        marker=(client,self.options,id(a.h))
        if self.last_draw!=marker:
            image,x,y=picks.overlay(a.h,self.options,client.w,client.h)
            if native.foreground()==client.handle:
                self.hud.display(image,client.x+x,client.y+y)
                self.last_draw=marker
        elif now>=self.next_layer_check:
            self.next_layer_check=now+.5
            self.hud.maintain(client)

    def close(self):
        self.root.after_cancel(self.timer)
        self.reset()
        if self.panel:
            self.panel.close()
        self.hud.close()
        self.tasks.put(None)
        self.worker.join(timeout=.8)
        self.root.destroy()
