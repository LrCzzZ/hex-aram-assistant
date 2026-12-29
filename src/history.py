"""Local-only match notebook. Store no identity, screenshots or raw client responses."""
from contextlib import closing
from functools import lru_cache
import json
import os
from pathlib import Path
import sqlite3
import uuid

FOLDER=Path(os.environ['LOCALAPPDATA'])/'HexAssistant'


class History:
    def __init__(self,folder=FOLDER):
        self.path=folder/'matches.sqlite3'
        self.preference=folder/'history-enabled'
        self.enabled=self.preference.exists()
        self.token=None
        self.session=None
        self.last=None
        self.outcome=''
        self.error=''

    def toggle(self,on):
        try:
            if on:
                self.preference.parent.mkdir(parents=True,exist_ok=True)
                self.preference.touch()
            else:
                self.preference.unlink(missing_ok=True)
            self.enabled=on
            self.error=''
            self.stats.cache_clear()
        except OSError:
            self.error='无法保存本地开关'

    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(self.path,timeout=.025)
        db.execute("""CREATE TABLE IF NOT EXISTS matches (
            id TEXT PRIMARY KEY, patch TEXT NOT NULL, hero TEXT NOT NULL,
            picks TEXT NOT NULL, confirmed INTEGER NOT NULL, result TEXT NOT NULL,
            started TEXT DEFAULT (datetime('now','localtime')))""")
        db.execute("CREATE INDEX IF NOT EXISTS by_hero ON matches(patch,hero)")
        return db

    def enter(self,session):
        if session!=self.session:
            self.session=session
            self.token=uuid.uuid4().hex
            self.last=None
            self.outcome=''

    def sync(self,ledger,outcome=''):
        self.enter(ledger.session)
        if not self.enabled or not self.session:
            return
        if outcome in ('Win','Lose'):
            self.outcome=outcome
        if not ledger.owned and not self.last:
            return
        row=(tuple(ledger.owned),not ledger.inferred,self.outcome)
        if self.last==row:
            return
        _,(patch,hero)=self.session
        with closing(self.connect()) as db, db:
            db.execute("""INSERT INTO matches(id,patch,hero,picks,confirmed,result)
                VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET
                picks=excluded.picks, confirmed=excluded.confirmed,
                result=CASE WHEN excluded.result='' THEN matches.result ELSE excluded.result END""",
                (self.token,patch,hero,json.dumps(row[0]),int(row[1]),row[2]))
        self.last=row
        self.changed()

    def changed(self):
        self.stats.cache_clear()
        self.error=''

    def recent(self):
        if not self.path.exists():
            return []
        with closing(self.connect()) as db:
            return db.execute("""SELECT id,started,patch,hero,picks,confirmed,result
                                 FROM matches ORDER BY rowid DESC LIMIT 100""").fetchall()

    def complete(self,token,result):
        if result not in ('Win','Lose'):
            raise ValueError('请选择胜负')
        with closing(self.connect()) as db, db:
            db.execute("UPDATE matches SET result=?, confirmed=1 WHERE id=?",(result,token))
        if token==self.token:
            self.outcome=result
        self.changed()

    @lru_cache(maxsize=32)
    def stats(self,patch,hero,prefix,exclude):
        # Compare only the next observed choice after the exact ordered prefix.
        if not self.path.exists():
            return {}
        totals={}
        with closing(self.connect()) as db:
            for raw,result in db.execute("""SELECT picks,result FROM matches
                WHERE patch=? AND hero=? AND id<>? AND confirmed=1 AND result IN ('Win','Lose')""",
                                          (patch,hero,exclude)):
                try:
                    ids=json.loads(raw)
                    if not isinstance(ids,list) or len(ids)<=len(prefix) or tuple(ids[:len(prefix)])!=prefix:
                        continue
                    if not all(isinstance(k,str) and k.isdecimal() for k in ids):
                        continue
                    key=ids[len(prefix)]
                except (ValueError,TypeError):
                    continue
                entry=totals.setdefault(key,[0,0])
                entry[0]+=int(result=='Win')
                entry[1]+=1
        return totals

    def details(self,ledger,cards):
        if not self.enabled or not ledger.session or ledger.inferred or not cards:
            return ()
        patch,hero=ledger.session[1]
        rates=self.stats(patch,hero,tuple(ledger.owned),self.token or '')
        labels=[]
        for card in cards:
            wins,n=rates.get(card.key,(0,0))
            label=''
            if n and not card.fuzzy:
                tag=' · 小样本' if n<30 else ''
                label=f'本机 {wins/n:.1%}  {wins}/{n} 胜{tag}'
            labels.append(label)
        return tuple(labels) if any(labels) else ()


def dialog(live):
    import tkinter as tk
    from tkinter import ttk
    app=live.app
    book=live.history
    ledger=live.ledger
    window=tk.Toplevel(app.r)
    window.title('本局记录与本机组合统计')
    window.configure(bg=app.B,padx=14,pady=14)
    enabled=tk.BooleanVar(window,value=book.enabled)
    def toggle():
        book.toggle(enabled.get())
        enabled.set(book.enabled)
        populate()
    line=app.box(window)
    tk.Checkbutton(line,text='保存在本机',variable=enabled,command=toggle,
                   fg=app.G,bg=app.B,selectcolor=app.P).pack(side='left')
    app.label(line,'关闭后停止写入和推荐，已保存的记录保留。',app.D,9)
    session=ledger.session
    current=app.label(app.box(window),'',app.Y,10)
    def append_pick():
        if not session or ledger.session!=session:
            status.configure(text='尚未同步对局，请在进入对局后打开记录')
            return
        ids=[k for k,v in app.a.items() if v['name']==choice.get().strip()]
        if len(ids)!=1:
            status.configure(text='请选择唯一的海克斯完整名称')
            return
        ledger.remember(ids[0])
        ledger.inferred.discard(ids[0])
        ledger.guess=None
        save()

    def confirm():
        if session and ledger.session==session:
            ledger.inferred.clear()
            ledger.recent=None
            ledger.guess=None
            save()
    def remove():
        if session and ledger.session==session and ledger.owned:
            ledger.inferred.discard(ledger.owned.pop())
            ledger.guess=None
            save()
    def save():
        try:
            book.sync(ledger)
        except Exception:
            book.error='本机记录暂不可用'
        populate()
    bar=app.box(window)
    app.btn(bar,'确认本局推测',confirm)
    app.btn(bar,'撤销末项',remove)
    app.label(bar,'核对推测和顺序后再确认。历史统计按记录顺序匹配。',app.D,9)
    row=app.box(window)
    choice=ttk.Combobox(row,values=sorted({v['name'] for v in app.a.values()}),width=26)
    choice.pack(side='left')
    app.btn(row,'补记本局海克斯',append_pick)
    app.label(row,'输入完整名称或从下拉列表选择',app.D,9)
    listing=ttk.Treeview(window,columns=('date','champ','picks','result'),show='headings',height=9)
    for col,title,width in [('date','首次记录时间',156),('champ','数据版本 · 英雄',145),
                            ('picks','已记录海克斯',365),('result','结果',75)]:
        listing.heading(col,text=title)
        listing.column(col,width=width)
    listing.pack(pady=10)
    status=app.label(app.box(window),'',app.D,9)
    def names(keys):
        return ' → '.join(app.a.get(k,{}).get('name',k) for k in keys)
    def populate():
        current.configure(text='本局  '+(names(ledger.owned) or '暂无记录'))
        listing.delete(*listing.get_children())
        try:
            for token,date,patch,hero,raw,checked,win in book.recent():
                label=('' if checked else '待确认 · ')+names(json.loads(raw))
                result={'Win':'胜','Lose':'负'}.get(win,'待补录')
                listing.insert('','end',iid=token,values=(date,patch+' · '+app.h.get(hero,{}).get('name',hero),label,result))
        except Exception:
            book.error='无法读取本机记录'
        status.configure(text=book.error or '最近 100 局 · 选中一行可核对并补录胜负。只有确认并有结果的记录参与统计。')
    def finish(win):
        selection=listing.selection()
        if not selection or not book.enabled:
            status.configure(text='请开启本机记录并选中需要核对的对局')
            return
        try:
            if selection[0]==book.token:
                confirm()
            book.complete(selection[0],win)
            populate()
        except Exception:
            status.configure(text='保存失败，请检查本机数据目录')
    bottom=app.box(window)
    app.btn(bottom,'确认该局获胜',lambda:finish('Win'))
    app.btn(bottom,'确认该局落败',lambda:finish('Lose'))
    app.btn(bottom,'关闭',window.destroy)
    populate()
