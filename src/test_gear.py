from unittest.mock import patch
from pathlib import Path
import tempfile
import tkinter as tk
import assistant as app
import native,gear

app.r.withdraw()
with tempfile.TemporaryDirectory() as directory:
    path=Path(directory)/'layout.json'
    path.write_text('invalid')
    panel=gear.Panel(tk.BooleanVar(value=True),path)
    try:
        import ctypes as ct
        send=native.bind(native.user,'SendMessageW',ct.c_ssize_t,native.H,native.U,ct.c_size_t,ct.c_ssize_t)
        handle=panel.surface.hwnd
        assert send(handle,0x84,0,0)==-1
        panel.interact(True)
        assert send(handle,0x84,0,0)==1
        assert send(handle,0x21,0,0)==3
        send(handle,0x201,0,(10<<16)|50)
        assert panel.events.pop()==('row',50,10)
        assert send(panel.header.hwnd,0x84,0,0)==1
        assert send(panel.header.hwnd,0x21,0,0)==3
        panel.interact(False)
        win=native.Window(123,-19200,0,1920,1080)
        with patch.object(native,'foreground',return_value=123), patch.object(native,'key_down',return_value=0):
            panel.step(app,win,'157',())
            assert panel.surface.visible and not panel.active
            panel.action('row',140,18)
            pin=panel.route
            assert pin
            panel.step(app,win,None,())
            assert not panel.surface.visible
            panel.step(app,win,'157',())
            assert panel.route==pin
            panel.step(app,win,'99',())
            assert panel.route is None
            panel.step(app,win,'157',())
            height=panel.size[1]
            panel.step(app,win,'157',(1,))
            assert panel.size[1]<height
            panel.step(app,win,'157',(1,),held=('3081',))
            assert len(panel.visible)==1
            panel.action('row',120,112)
            assert panel.route is None
            panel.step(app,win,'157',())
            panel.action('press',270,14)
            assert gear.settings(path)['locked']
            panel.action('press',50,10)
            assert not panel.drag
            panel.action('press',270,14)
            panel.action('press',50,10)
            with patch.object(native,'key_down',side_effect=lambda k:32768 if k in (1,18) else 0), patch.object(app.r,'winfo_pointerxy',return_value=(-18380,630)):
                panel.step(app,win,'157',())
                assert panel.active and panel.pos==(-18430,620)
            with patch.object(app.r,'winfo_pointerxy',return_value=(-18380,630)):
                panel.step(app,win,'157',())
            assert not panel.active and gear.settings(path)==panel.cfg
            panel.hide()
            assert not panel.surface.visible
    finally:
        panel.close()
app.r.destroy()
print('Equipment panel: scaling, drag, monitor offset, lock, fold, persistence OK')
