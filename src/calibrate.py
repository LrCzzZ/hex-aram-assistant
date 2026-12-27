"""Two-point title calibration. Only three relative coordinates are persisted."""
import json
import os
from pathlib import Path
from tkinter import filedialog, messagebox
import tkinter as tk

from PIL import Image, ImageTk
from vision import Layout

SETTINGS = Path(os.environ['LOCALAPPDATA'])/'HexAssistant'/'layout.json'
FORMATS = [('完整游戏截图','*.png *.jpg *.jpeg *.bmp *.webp')]


def read():
    try:
        return Layout(**json.loads(SETTINGS.read_bytes()))
    except (ValueError,TypeError,OSError):
        return Layout()


def save(layout):
    SETTINGS.parent.mkdir(parents=True,exist_ok=True)
    SETTINGS.write_text(json.dumps(vars(layout)),encoding='utf8')


def open_dialog(controller):
    a = controller.app
    screen = tk.Toplevel(a.r)
    screen.title('海克斯标题定位')
    screen.configure(bg=a.B,padx=12,pady=8)
    screen.transient(a.r)
    line = a.box(screen)
    count = tk.IntVar(value=3)
    note = a.label(a.box(screen),'请选择一张包含所有选项的完整游戏截图，只在本机处理。',a.Y)
    canvas = tk.Canvas(screen,width=740,height=100,bg=a.P,highlightthickness=0)
    canvas.pack()
    points = []
    path = None

    def clear():
        canvas.delete('markers')
        points.clear()
        if path:
            note.config(text='依次点击最左、最右两张卡片的标题文字中心。')

    def commit(layout,selected):
        try:
            save(layout)
        except OSError as exc:
            messagebox.showerror('保存校准失败',str(exc),parent=screen)
            return
        screen.destroy()
        controller.layout=layout
        controller.reset()
        if selected and a.current:
            controller.scheduled=('file',selected)
            controller.set_status('已校准，识别中…')
        else:
            controller.set_status('已恢复默认位置' if not selected else '已保存校准')

    def load():
        nonlocal path
        chosen=filedialog.askopenfilename(parent=screen,title='用于定位海克斯标题的完整截图',filetypes=FORMATS)
        if not chosen:
            return
        try:
            with Image.open(chosen) as img:
                if img.width<640 or img.height<360:
                    raise ValueError('需要至少 640 × 360 的完整游戏截图')
                img.thumbnail((min(1550,screen.winfo_screenwidth()-90),
                               min(870,screen.winfo_screenheight()-240)),Image.Resampling.LANCZOS)
                picture=ImageTk.PhotoImage(img)
        except (OSError,ValueError) as exc:
            messagebox.showerror('无法读取截图',str(exc),parent=screen)
            return
        path=chosen
        canvas.delete('all')
        canvas.picture=picture
        canvas.config(width=picture.width(),height=picture.height())
        canvas.create_image(0,0,image=picture,anchor='nw')
        clear()
        screen.update_idletasks()
        screen.geometry(f'+{max(0,(screen.winfo_screenwidth()-screen.winfo_reqwidth())//2)}+40')

    def mark(event):
        if not path:
            return
        if len(points)==2:
            clear()
        x,y=event.x,event.y
        points.append((x,y))
        canvas.create_oval(x-6,y-6,x+6,y+6,outline=a.G,width=2,tags='markers')
        if len(points)==1:
            note.config(text='再点击最右侧标题的文字中心。')
            return
        try:
            layout=Layout.from_clicks(canvas.picture.width(),canvas.picture.height(),count.get(),*points)
        except ValueError as exc:
            note.config(text=str(exc)+'。重新点击左侧标题即可重试。')
            return
        for j in range(count.get()):
            cx=points[0][0]+j*layout.step*canvas.picture.height()
            cy=layout.level*canvas.picture.height()
            dx=.436*layout.step*canvas.picture.height()
            dy=.036*canvas.picture.height()
            canvas.create_rectangle(cx-dx,cy-dy,cx+dx,cy+dy,outline=a.G,width=2,tags='markers')
        note.config(text='确认框内包含每张卡片的标题后保存。需要调整时可重新点击。')

    def accept():
        if not path or len(points)!=2:
            note.config(text='请先选择截图并点击两个标题。')
            return
        try:
            layout=Layout.from_clicks(canvas.picture.width(),canvas.picture.height(),count.get(),*points)
            commit(layout,path)
        except ValueError as exc:
            note.config(text=str(exc))
    a.btn(line,'选择截图',load)
    for n in (3,4):
        tk.Radiobutton(line,variable=count,value=n,text=str(n)+' 张',command=clear,
                       bg=a.B,fg=a.F,selectcolor=a.P,activebackground=a.B,activeforeground=a.F).pack(side='left')
    a.btn(line,'保存并识别',accept)
    a.btn(line,'恢复默认',lambda:commit(Layout(),None))
    a.btn(line,'关闭',screen.destroy)
    canvas.bind('<Button-1>',mark)
    screen.grab_set()
