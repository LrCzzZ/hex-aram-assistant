"""A no-network smoke test for the final Windows binary."""
import ctypes as ct
from pathlib import Path
import engine, hud, live, picks, typeface, vision
from PIL import Image,ImageDraw

def run(app):
    meta,heroes,augments,stats,builds,items=engine.read()
    assert len(heroes)>=173 and len(augments)>=238 and app.current
    assert all(builds.get(key) and stats[key] for key in heroes)
    assert app.ht.exists('157') and app.rows['157'][0]=='yasuo'
    selftest=vision.Reader()
    try:
        import gear,history,routes
        assert typeface.PRIVATE_FONT.exists()
        assert len(routes.plans(app,'157'))==3
        assert gear.icon('3032') is not None
        assert gear.render(app,'157',gear.DEFAULT,False,held=('3081',)).getbbox()
        assert history.sqlite3.sqlite_version
        # The packaged binary must instantiate both non-activating windows.
        import tkinter as tk
        panel=gear.Panel(tk.BooleanVar(master=app.r,value=True))
        try:
            assert panel.header.hwnd and panel.surface.hwnd!=panel.header.hwnd
            assert not panel.active
        finally:
            panel.close()
        names=vision.Names(augments)
        cards=selftest.screenshot(live.demo_band(augments,stats['157']),names)
        assert tuple(k.key for k in cards)==('3081','3173','3132'), cards
        assert hud.summary(app,'157',cards)[1]
        img,x,y=hud.layout(app,'157',cards,1920,1080,preview=True)
        assert img.getbbox()
        picker=picks.Reader(selftest)
        frame=picks.example()
        choices=picker.scan(frame.crop,*frame.size,heroes)
        assert tuple(k.key for k in choices)==picks.DEMO
        assert picks.overlay(heroes,choices,*frame.size)[0].getbbox()
        frame=Image.new('RGB',(1920,1080),'#0c1525')
        draw=ImageDraw.Draw(frame)
        draw.text((960,184),'选择你的英雄',font=hud.font(39,True),fill='#f1ddb3',anchor='mm')
        for i,k in enumerate(('157','4','22')):
            draw.text((620+340*i,643),heroes[k]['title'],font=hud.font(29,True),fill='#f0e1c6',anchor='mm')
        assert tuple(c.key for c in picker.scan(frame.crop,*frame.size,heroes))==('157','4','22')
        if engine.FROZEN:
            library=ct.WinDLL('kernel32')
            library.GetModuleHandleW.restype=ct.c_void_p
            library.GetModuleFileNameW.argtypes=[ct.c_void_p,ct.c_wchar_p,ct.c_uint]
            for lib in ('msvcp140.dll','msvcp140_1.dll','vcruntime140.dll','vcruntime140_1.dll'):
                handle=library.GetModuleHandleW(lib)
                assert handle,lib
                buffer=ct.create_unicode_buffer(4096)
                library.GetModuleFileNameW(handle,buffer,len(buffer))
                assert Path(buffer.value).is_relative_to(engine.ROOT),lib
        return True
    finally:
        selftest.close()
