"""Windows smoke test using only a local borderless demo, not a League process."""
from time import monotonic,sleep
from unittest.mock import patch
import assistant as app
import native
from live import Live

root=app.r
live=Live(app)
root.after_cancel(live.timer)
root.update()
# Reproduce opening preview from the foreground assistant, not from a shell.
root.focus_force()
root.update()
app.hq.set('亚索')

def step_until(check):
    end=monotonic()+5
    while monotonic()<end:
        root.update()
        live.step(monotonic())
        if check():
            return
        sleep(.04)
    raise AssertionError(live.last_status)

try:
    live.preview(True)
    step_until(lambda:live.demo_window and live.hud.visible)
    root.update()
    demo=live.demo_window
    hwnd=int(str(demo.wm_frame()),0)
    win=native.dimensions(hwnd)
    print('Monitor',native.monitor_bounds(hwnd),'client',win)
    assert native.covers_monitor(win)
    assert native.above(live.hud.hwnd,hwnd)
    assert native.foreground()!=live.hud.hwnd
    step_until(lambda:live.panel and live.panel.header.visible and live.panel.surface.visible)
    panel=live.panel
    hit=native.bind(native.user,'WindowFromPoint',native.H,native.wt.POINT)
    assert hit(native.wt.POINT(panel.pos[0]+25,panel.pos[1]+12))==panel.header.hwnd
    assert native.foreground()==hwnd
    live.demo_window=None
    live.reset()
    assert not panel.header.visible and not panel.surface.visible
    try:
        with patch.object(native,'active_game',return_value=win), \
             patch.object(native,'foreground',return_value=hwnd), \
             patch.object(live,'locked','157'):
            step_until(lambda: live.hud.visible and live.cards)
            assert live.fullscreen and len(live.cards)==3
            assert native.above(live.hud.hwnd,hwnd)
            print('Recognized', [app.a[c.key]['name'] for c in live.cards])
            native.move(hwnd,-1,0,0,0,0,0x53)
            assert not native.above(live.hud.hwnd,hwnd)
            step_until(lambda: native.above(live.hud.hwnd,hwnd))
            assert native.foreground()!=live.hud.hwnd
            print('Recovered after Z-order change')
        live.step(monotonic())
        assert not live.hud.visible
        print('Hidden when leaving fullscreen game')
    finally:
        demo.destroy()
finally:
    live.close()
