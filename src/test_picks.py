"""Local client fixture, no League login or active queue required."""
import time
import tkinter as tk
from unittest.mock import patch
from PIL import Image,ImageDraw,ImageTk,ImageOps

import assistant as app
import live
import picks
import hud
import vision
import native


def opening(keys):
    image=Image.new('RGB',(1920,1080),'#0c1525')
    draw=ImageDraw.Draw(image)
    draw.text((960,184),'选择你的英雄',font=hud.font(39,True),fill='#f1ddb3',anchor='mm')
    for idx,k in enumerate(keys):
        x=960+(idx-(len(keys)-1)/2)*340
        draw.text((x,643),app.h[k]['title'],font=hud.font(29,True),fill='#f0e1c6',anchor='mm')
    return image


def recognize():
    reader=vision.Reader()
    scanner=picks.Reader(reader)
    def scan(im):
        return scanner.scan(im.crop,*im.size,app.h)
    try:
        assert set(picks.bank()[0])==set(app.h)
        for w in [1280,1600,1920,2560,3840]:
            for keys in [('157','4','22'),('99','10'),('11','81','64')]:
                img=opening(keys).resize((w,w*9//16))
                cards=scan(img)
                assert tuple(c.key for c in cards)==keys,(w,keys,cards)
                assert picks.best(cards,app.h).key==max(keys,key=lambda k:app.h[k]['win_rate'])
                panel,left,top=picks.overlay(app.h,cards,*img.size)
                assert top>=img.height*.67 and left>0 and left+panel.width<w
            bench=scan(picks.example().resize((w,w*9//16)))
            assert tuple(c.key for c in bench)==picks.DEMO,(w,bench)
        frame=picks.example()
        box=(616,16,688,88)
        frame.paste(ImageOps.grayscale(frame.crop(box)),box)
        enhanced=scanner.scan(frame.crop,*frame.size,app.h,True)
        assert any(c.kind=='waiting' and c.key=='157' for c in enhanced)
        assert picks.best(enhanced,app.h).key!='157'
        gray=ImageOps.grayscale(frame).convert('RGB')
        cooling=scanner.scan(gray.crop,*gray.size,app.h,True)
        assert len(cooling)==10 and not picks.best(cooling,app.h)
        assert picks.overlay(app.h,cooling,1920,1080)[0].getbbox()
        r,g,b=gray.split()
        tinted=Image.merge('RGB',(r.point(lambda n:n+5),g,b.point(lambda n:n-5)))
        assert not picks.best(scanner.scan(tinted.crop,*tinted.size,app.h,True),app.h)
        lone=gray.copy()
        lone.paste('#0b1525',(606,8,1400,90))
        with patch.object(picks,'ocr',return_value=[(20,20,'可选')]):
            assert scanner.scan(lone.crop,*lone.size,app.h,True)[0].kind=='waiting'
        memory=picks.SlotMemory()
        assert memory.accept(1,'a',.85,.17,0)
        assert memory.accept(1,'a',.86,.17,.1)
        assert memory.accept(1,'a',.6,.07,.4)
        assert not memory.accept(1,'a',.6,.07,1.2)
        for t in (2,2.1):
            memory.finish(bench,t)
        assert not memory.accept(564,'other',.66,.08,2.2)
        memory.finish((),2.4)
        assert not memory.known
        for angle in range(0,360,45):
            mask=gray.copy()
            draw=ImageDraw.Draw(mask)
            draw.arc((619,19,685,85),angle,angle+130,fill='white',width=5)
            draw.ellipse((644,44,660,60),fill='#222222')
            results=scanner.scan(mask.crop,*mask.size,app.h,True,memory)
            assert any(c.key=='157' and c.kind=='waiting' for c in results)
        disabled=scan(frame)
        assert len(disabled)==9 and '157' not in [c.key for c in disabled]
        assert '157' not in [c.key for c in picks.stable(bench,disabled)]
        assert '157' not in [c.key for c in picks.stable(disabled,bench)]
        frame.paste('#0b1525',(606,8,1400,90))
        draw=ImageDraw.Draw(frame)
        draw.text((188,190),'疾风剑豪',font=hud.font(22,True),fill='#ffffff',anchor='lm')
        draw.text((188,310),'德玛西亚之力',font=hud.font(22,True),fill='#f5d492',anchor='lm')
        own=scan(frame)
        assert [(c.key,c.kind) for c in own]==[('22','bench'),('86','self')],own
        assert picks.best(own,app.h).kind=='self'
        assert not scan(Image.new('RGB',(1920,1080),'#142539'))
        print('Opening cards, 10 slots, 5 scales, disabled slots, teammate exclusion, retain current: OK')
    finally:
        reader.close()


def surface():
    root=app.r
    root.withdraw()
    ui=live.Live(app)
    root.after_cancel(ui.timer)
    frame=tk.Toplevel(root)
    frame.title('选人测试窗口')
    frame.geometry('1280x720+70+55')
    frame.attributes('-topmost',True)
    image=ImageTk.PhotoImage(picks.example().resize((1280,720)))
    label=tk.Label(frame,image=image,bd=0,padx=0,pady=0)
    label.pack()
    root.update()
    hwnd=int(str(frame.wm_frame()),0)
    win=native.dimensions(hwnd)
    def until(check):
        start=time.monotonic()
        while time.monotonic()-start<5:
            root.update()
            ui.step(time.monotonic())
            if check():
                return
            time.sleep(.04)
        raise AssertionError((ui.last_status,ui.options,ui.error))
    try:
        with patch.object(native,'active_game',return_value=None), \
             patch.object(native,'active_client',return_value=win), \
             patch.object(native,'foreground',return_value=hwnd):
            until(lambda:ui.hud.visible and len(ui.options)==10)
            assert '亚索' in ui.last_status
            at_point=native.bind(native.user,'WindowFromPoint',native.H,native.wt.POINT)
            target=at_point(native.wt.POINT(win.x+435,win.y+74))
            assert target==hwnd or native.user.IsChild(hwnd,target)
            blank=ImageTk.PhotoImage(Image.new('RGB',(1280,720),'#101522'))
            label.config(image=blank)
            until(lambda:not ui.hud.visible)
            cards=ImageTk.PhotoImage(opening(['99','10']).resize((1280,720)))
            label.config(image=cards)
            until(lambda:ui.hud.visible and len(ui.options)==2 and ui.options[0].kind=='card')
            ui.pick_enabled.set(False)
            ui.reset()
            assert not ui.hud.visible
        frame.destroy()
        ui.step(time.monotonic())
        root.deiconify()
        ui.show_choices(False)
        until(lambda:ui.demo_window is not None)
        assert '亚索' in ui.last_status
        print('Live scan, transparent overlay, replacements, hide and preview: OK')
    finally:
        ui.close()


if __name__=='__main__':
    app.r.withdraw()
    recognize()
    surface()
