"""Exercise the real layered windows over a local fixture. Never click the desktop."""
import ctypes as ct
from pathlib import Path
import tempfile
import tkinter as tk
from unittest.mock import patch

import assistant as app
import gear
import native


def run():
    root=app.r
    root.geometry('900x600+40+40')
    root.attributes('-topmost',True)
    root.update()
    hwnd=int(root.wm_frame(),0)
    win=native.dimensions(hwnd)
    hit=native.bind(native.user,'WindowFromPoint',native.H,native.wt.POINT)
    send=native.bind(native.user,'SendMessageW',ct.c_ssize_t,native.H,native.U,
                     ct.c_size_t,ct.c_ssize_t)
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/'test.json'
        panel=gear.Panel(tk.BooleanVar(value=True),path)
        keys=set()
        pointer=[0,0]

        def tick(cards=()):
            panel.step(app,win,'157',cards)
            root.update()

        def point(x,y):
            return tuple(a+round(b*panel.scale) for a,b in zip(panel.pos,(x,y)))

        def click(x,y):
            # Ask the OS for the recipient BEFORE dispatching: directly targeting
            # a known HWND misses regressions where a transparent style eats clicks.
            where=native.wt.POINT(*point(x,y))
            target=hit(where)
            assert target==(panel.header if y<gear.HEADER else panel.surface).hwnd
            assert send(target,0x21,hwnd,1|(0x201<<16))==3  # MA_NOACTIVATE
            origin=native.wt.POINT()
            assert native.origin(target,native.ref(origin))
            pos=((where.y-origin.y)<<16)|(where.x-origin.x)
            pointer[:]=[where.x,where.y]
            send(target,0x201,1,pos)
            send(target,0x202,0,pos)

        try:
            with patch.object(native,'foreground',return_value=hwnd), \
                 patch.object(native,'key_down',side_effect=lambda k:32768 if k in keys else 0), \
                 patch.object(root,'winfo_pointerxy',side_effect=lambda:tuple(pointer)):
                for zoom in (70,100,150):
                    panel.cfg.update(gear.DEFAULT,zoom=zoom,x=.1,y=.12)
                    tick()
                    initial=panel.pos
                    through=hit(native.wt.POINT(*point(100,80)))
                    assert through==hwnd or native.user.IsChild(hwnd,through)
                    click(270,21)
                    tick()
                    assert panel.cfg['locked']
                    click(70,16)
                    pointer[0]+=90
                    tick()
                    assert panel.pos==initial
                    click(270,21)
                    tick()
                    click(70,16)
                    pointer[0]+=75
                    pointer[1]+=45
                    tick()
                    assert panel.pos==(initial[0]+75,initial[1]+45)
                    assert panel.drag is None and gear.settings(path)==panel.cfg
                    click(325,20)
                    tick()
                    assert panel.cfg['fold'] and len(panel.visible)==1
                    click(325,20)
                    tick()
                    assert len(panel.visible)==3
                    tick((1,))
                    assert len(panel.visible)==1
                    click(330,21)
                    tick((1,))
                    assert len(panel.visible)==3
                    tick()
                    click(220,21)
                    tick()
                    assert panel.active and panel.editing
                    route=tuple(panel.visible[1]['items'])
                    click(100,180)
                    tick()
                    assert panel.route==route
                    click(100,80)
                    tick()
                    assert panel.route is None
                    click(220,21)
                    tick()
                    assert not panel.active
                    keys.add(18)
                    tick()
                    assert hit(native.wt.POINT(*point(100,80)))==panel.surface.hwnd
                    keys.clear()
                    tick()
                    click(386,20)
                    tick()
                    assert not panel.enabled.get() and not panel.header.visible and not panel.surface.visible
                    keys.update((17,18,69))
                    tick()
                    assert panel.enabled.get() and panel.header.visible and panel.surface.visible
                    keys.clear()
                    tick()
                    print(f'{zoom}%: title drag, lock, fold, routes, pass-through, close/reopen OK')
        finally:
            panel.close()
            root.destroy()


if __name__=='__main__':
    run()
