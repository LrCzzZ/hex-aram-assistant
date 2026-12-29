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
        win=native.Window(123,-1920,0,1920,1080)
        with patch.object(native,'foreground',return_value=123), patch.object(native,'key_down',return_value=0):
            panel.step(app,win,'157',())
            assert panel.surface.visible and not panel.active
            height=panel.size[1]
            panel.step(app,win,'157',(1,))
            assert panel.size[1]<height
            panel.step(app,win,'157',())
            panel.action('press',270,14)
            assert gear.settings(path)['locked']
            panel.action('press',50,10)
            assert not panel.drag
            panel.action('press',270,14)
            panel.action('press',50,10)
            with patch.object(native,'key_down',side_effect=lambda k:32768 if k in (1,18) else 0), patch.object(app.r,'winfo_pointerxy',return_value=(-1100,630)):
                panel.step(app,win,'157',())
                assert panel.active and panel.pos==(-1150,620)
            panel.step(app,win,'157',())
            assert not panel.active and gear.settings(path)==panel.cfg
            panel.hide()
            assert not panel.surface.visible
    finally:
        panel.close()
app.r.destroy()
print('Equipment panel: scaling, drag, monitor offset, lock, fold, persistence OK')
