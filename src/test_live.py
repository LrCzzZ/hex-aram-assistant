"""Offline tests with the packaged OCR models and an in-memory GUI fixture."""
import tempfile
from pathlib import Path
import time
import tkinter as tk
from unittest.mock import patch
from PIL import Image, ImageDraw, ImageTk

import assistant as a
import native
import live
import hud
import vision


def synthetic(w,h,words,layout=vision.Layout()):
    img = Image.new('RGB',(w,h),'#101522')
    draw = ImageDraw.Draw(img)
    for i,s in enumerate(words):
        x = w/2+(layout.offset+(i-(len(words)-1)/2)*layout.step)*h
        draw.text((x,h*layout.level),s,font=hud.font(round(.024*h), True),
                  anchor='mm',fill='#f3e5bc')
    return img


def ocr():
    reader=vision.Reader()
    names=vision.Names(a.a)
    try:
        for w,h in ((1280,720),(1920,1080),(2560,1440),(3440,1440),(3840,2160)):
            for ids in (['3081','3173','3132'],['1037','1048','1006','1077']):
                img=synthetic(w,h,[a.a[k]['name'] for k in ids])
                cards=reader.screenshot(img,names)
                print(w,h,[(c.key,c.text) for c in cards])
                assert [x.key for x in cards]==ids
            assert not reader.screenshot(synthetic(w,h,['攻击力','护甲','移动速度']),names)
            assert not reader.screenshot(Image.new('L',(w,h),0),names)
        uncertain=names.match('命远之武器')
        assert uncertain.fuzzy and uncertain.key=='3081'
        assert not names.match('罪恶快感').key
        layout=vision.Layout.from_clicks(1920,1080,3,(605,505),(1415,505))
        frame=synthetic(1920,1080,['命运之武器','厄运','王冠之重'],layout)
        assert not reader.screenshot(frame,names)
        assert [x.key for x in reader.screenshot(frame,names,layout)]==['3081','3173','3132']
        assert not hud.summary(a,'157',[uncertain,*cards])[1]
        assert not hud.summary(a,'157',[vision.Card(),*cards])[1]
        assert not hud.summary(a,None,cards)[1]
        assert hud.summary(a,'157',[vision.Card(k) for k in ['3081','3173','3132']])[1]=='3132'
        payload={'activePlayer':{'riotId':'B#2'},'allPlayers':[
            {'riotId':'A#1','championName':'阿狸'},
            {'riotId':'B#2','rawChampionName':'game_character_displayname_MasterYi'}]}
        assert vision.player_id(payload,a.h,a.rows)=='11'
        payload['activePlayer']['riotId']='not-in-game'
        assert vision.player_id(payload,a.h,a.rows) is None
    finally:
        reader.close()


def gui():
    # An isolated, self-owned window replaces the game in this test.
    root=a.r
    root.withdraw()
    app=live.Live(a)
    app.layout=vision.Layout()
    root.after_cancel(app.timer)
    w,h=1280,720
    frame=tk.Toplevel(root)
    frame.title('HexAssistant local OCR fixture')
    frame.geometry(f'{w}x{h}+60+60')
    canvas=tk.Canvas(frame,borderwidth=0,highlightthickness=0,bg='#101522')
    canvas.pack(fill='both',expand=True)
    photo=ImageTk.PhotoImage(synthetic(w,h,['命运之武器','厄运','王冠之重']))
    picture=canvas.create_image(0,0,anchor='nw',image=photo)
    frame.update()
    hwnd=frame.wm_frame()
    hwnd=int(hwnd,0) if isinstance(hwnd,str) else hwnd
    frame.attributes('-topmost',True)
    frame.lift()
    frame.update()
    win=native.dimensions(hwnd)
    assert win and win.w==w and win.h==h,win
    hit=native.bind(native.user,'WindowFromPoint',native.H,native.wt.POINT)
    for col in (-1,0,1):
        point=native.wt.POINT(round(win.x+w/2+col*.342*h),round(win.y+.41*h))
        target=hit(point)
        assert target==hwnd or native.user.IsChild(hwnd,target),'test window obscured'
    assert native.active_game() is None
    def until(predicate):
        start=time.monotonic()
        while time.monotonic()-start<4:
            root.update()
            app.step(time.monotonic())
            if predicate():
                return
            time.sleep(.04)
        raise AssertionError((app.last_status,app.cards,app.error,app.busy))
    get_foreground=native.foreground

    with patch.object(native,'active_game',return_value=win), \
            patch.object(native,'foreground',return_value=hwnd), \
            patch.object(vision,'current_player',return_value='157'):
        until(lambda: app.cards and app.hud.visible)
        assert [c.key for c in app.cards]==['3081','3173','3132']
        assert a.current=='157'
        assert get_foreground()!=app.hud.hwnd
        point=native.wt.POINT(win.x+win.w//2,win.y+46)
        target=hit(point)
        assert target!=app.hud.hwnd and target,'overlay intercepted a click'
        assert native.user.IsChild(hwnd,target) or target==hwnd
        with patch.object(native,'key_down',return_value=-32768):
            app.step(time.monotonic())
            assert app.hidden and not app.hud.visible
        app.reset()
        app.only_cards.set(True)
        until(lambda: app.cards and app.hud.visible)
        canvas.delete(picture)
        frame.update()
        until(lambda: not app.cards and not app.hud.visible)
        print('Windows capture, OCR, automatic hero, overlay, click-through and hide verified')
    app.step(time.monotonic())
    assert not app.hud.visible and not app.game
    frame.destroy()
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/'sample.png'
        synthetic(w,h,['命运之武器','厄运','王冠之重']).save(path)
        with patch.object(live.filedialog,'askopenfilename',return_value=str(path)):
            app.import_file()
        until(lambda: len(a.picks)==3)
        assert '王冠之重' in a.tip['text']
        print('Screenshot import verified')
    app.close()


if __name__=='__main__':
    a.r.withdraw()
    ocr()
    gui()
