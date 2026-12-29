"""Small Win32 surface. No hooks, input synthesis or process memory access."""
import ctypes as ct
from ctypes import wintypes as wt
from dataclasses import dataclass
from PIL import Image

user = ct.WinDLL('user32', use_last_error=True)
gdi = ct.WinDLL('gdi32', use_last_error=True)
H, U, I, P, S = wt.HANDLE, wt.UINT, ct.c_int, ct.c_void_p, wt.LPCWSTR
ref = ct.byref
_instance = None


def bind(dll, name, result, *args):
    fun = getattr(dll, name)
    fun.argtypes = args
    fun.restype = result
    return fun


foreground = bind(user,'GetForegroundWindow',H)
get_title = bind(user,'GetWindowTextW',I,H,wt.LPWSTR,I)
get_class = bind(user,'GetClassNameW',I,H,wt.LPWSTR,I)
get_rect = bind(user,'GetClientRect',I,H,P)
origin = bind(user,'ClientToScreen',I,H,P)
minimized = bind(user,'IsIconic',I,H)
create = bind(user,'CreateWindowExW',H,U,S,S,U,I,I,I,I,H,H,H,P)
destroy = bind(user,'DestroyWindow',I,H)
show = bind(user,'ShowWindow',I,H,I)
update = bind(user,'UpdateLayeredWindow',I,H,H,P,P,H,P,U,P,U)
move = bind(user,'SetWindowPos',I,H,H,I,I,I,I,U)
window_neighbor = bind(user,'GetWindow',H,H,U)
monitor_for = bind(user,'MonitorFromWindow',H,H,U)
monitor_info = bind(user,'GetMonitorInfoW',I,H,P)
get_dc = bind(user,'GetDC',H,H)
release = bind(user,'ReleaseDC',I,H,H)
new_dc = bind(gdi,'CreateCompatibleDC',H,H)
delete_dc = bind(gdi,'DeleteDC',I,H)
dib = bind(gdi,'CreateDIBSection',H,H,P,U,P,H,U)
select = bind(gdi,'SelectObject',H,H,H)
delete = bind(gdi,'DeleteObject',I,H)
copy = bind(gdi,'BitBlt',I,H,I,I,I,I,H,I,I,U)
key_down = bind(user,'GetAsyncKeyState',ct.c_short,I)


def enable_dpi():
    try:
        bind(user,'SetProcessDpiAwarenessContext',I,H)(-4)
    except AttributeError:
        user.SetProcessDPIAware()


def activate_existing(title):
    """One HUD per desktop session, even if the shortcut is opened twice."""
    import time
    global _instance
    kernel = ct.WinDLL('kernel32', use_last_error=True)
    create_mutex = bind(kernel,'CreateMutexW',H,P,I,S)
    ct.set_last_error(0)
    _instance = create_mutex(None,False,r'Local\HexAssistant.Desktop.8EAA587B')
    if not _instance or ct.get_last_error()!=183:  # ERROR_ALREADY_EXISTS
        return False
    find = bind(user,'FindWindowW',H,S,S)
    activate = bind(user,'SetForegroundWindow',I,H)
    for _ in range(30):
        hwnd = find('TkTopLevel',title)
        if hwnd:
            if minimized(hwnd):
                show(hwnd,9)  # SW_RESTORE
            activate(hwnd)
            break
        time.sleep(.1)
    return True


@dataclass(frozen=True)
class Window:
    handle: int
    x: int
    y: int
    w: int
    h: int


class MonitorInfo(ct.Structure):
    _fields_ = [('size',U), ('bounds',wt.RECT), ('work',wt.RECT), ('flags',U)]


def monitor_bounds(hwnd):
    info = MonitorInfo()
    info.size = ct.sizeof(info)
    if not monitor_info(monitor_for(hwnd,2),ref(info)):
        raise ct.WinError(ct.get_last_error())
    b = info.bounds
    return b.left,b.top,b.right-b.left,b.bottom-b.top


def covers_monitor(game):
    """Physical client coverage, not a claim about a DXGI exclusive swap chain."""
    return all(abs(actual-expected)<=2 for actual,expected in
               zip((game.x,game.y,game.w,game.h),monitor_bounds(game.handle)))


def above(upper,lower):
    """Compare just these two windows, leaving other topmost apps alone."""
    hwnd = upper
    for _ in range(128):
        hwnd = window_neighbor(hwnd,3)  # GW_HWNDPREV, toward the front
        if not hwnd:
            return True
        if hwnd==lower:
            return False
    return True


def dimensions(handle):
    rect, point = wt.RECT(), wt.POINT()
    if not get_rect(handle,ref(rect)) or not origin(handle,ref(point)):
        return None
    if rect.right >= 640 and rect.bottom >= 360:
        return Window(handle, point.x,point.y,rect.right,rect.bottom)


def active_game():
    hwnd = foreground()
    if not hwnd or minimized(hwnd):
        return None
    cls, title = ct.create_unicode_buffer(128), ct.create_unicode_buffer(256)
    get_class(hwnd,cls,128)
    if cls.value != 'RiotWindowClass':
        return None
    get_title(hwnd,title,256)
    if 'league of legends' in title.value.lower() or '英雄联盟' in title.value:
        return dimensions(hwnd)


def active_client():
    """Only the League desktop client's visible selection surface."""
    hwnd = foreground()
    if not hwnd or minimized(hwnd):
        return None
    cls = ct.create_unicode_buffer(128)
    get_class(hwnd,cls,128)
    if cls.value != 'RCLIENT':
        return None
    win = dimensions(hwnd)
    if win and win.w>=800 and 1.66<=win.w/win.h<=1.89:
        return win


class Surface:
    def __init__(self,w,h):
        self.w,self.h = w,h
        self.dc = new_dc(None)
        self.bits = P()
        info = (ct.c_uint32 * 10)(40,w,-h,0x200001,0,0,0,0,0,0)
        self.bmp = dib(self.dc,ref(info),0,ref(self.bits),None,0)
        if not self.bmp:
            delete_dc(self.dc)
            raise ct.WinError(ct.get_last_error())
        self.old = select(self.dc,self.bmp)

    def close(self):
        select(self.dc,self.old)
        delete(self.bmp)
        delete_dc(self.dc)


def capture(game, box):
    # Only the requested region of the foreground game or client, in physical pixels.
    if foreground()!=game.handle:
        return None
    l,t,r,b = box
    frame = Surface(r-l,b-t)
    src = get_dc(None)
    try:
        if not src or not copy(frame.dc,0,0,frame.w,frame.h,src,game.x+l,game.y+t,0xCC0020):
            raise OSError('无法读取游戏画面')
        if foreground()!=game.handle:
            return None
        pixels = ct.string_at(frame.bits,frame.w*frame.h*4)
        return Image.frombytes('RGB',(frame.w,frame.h),pixels,'raw','BGRX')
    finally:
        if src:
            release(None,src)
        frame.close()


class Overlay:
    """A nonactivating topmost window. Only equipment controls opt into input."""
    def __init__(self,interactive=False):
        # WS_EX_NOACTIVATE | LAYERED | TOOLWINDOW | TRANSPARENT | TOPMOST
        self.hwnd = create(0x08080088 if interactive else 0x080800A8,'Static','HexAssistant HUD',0x80000000,
                           0,0,1,1,None,None,None,None)
        if not self.hwnd:
            raise ct.WinError(ct.get_last_error())
        self.visible = False

    def hide(self):
        if self.visible:
            show(self.hwnd,0)
            self.visible = False

    def close(self):
        if self.hwnd:
            destroy(self.hwnd)
            self.hwnd = None

    def bring_up(self):
        # HWND_TOPMOST, SWP_NOSIZE | NOMOVE | NOACTIVATE | SHOWWINDOW.
        if not move(self.hwnd,-1,0,0,0,0,0x0053):
            raise ct.WinError(ct.get_last_error())
        self.visible = True

    def reposition(self,x,y):
        # Move the existing bitmap, without another resize, redraw or activation.
        if not move(self.hwnd,None,x,y,0,0,0x0015):
            raise ct.WinError(ct.get_last_error())

    def maintain(self,game):
        if self.visible and not above(self.hwnd,game.handle) and foreground()==game.handle:
            self.bring_up()

    def display(self, image, x, y):
        # UpdateLayeredWindow requires premultiplied BGRA.
        red,green,blue,alpha = image.convert('RGBa').split()
        buf = Image.merge('RGBA',(blue,green,red,alpha)).tobytes()
        s = Surface(*image.size)
        try:
            ct.memmove(s.bits,buf,len(buf))
            target,start = wt.POINT(x,y),wt.POINT()
            size = wt.SIZE(*image.size)
            blend = (ct.c_ubyte*4)(0,0,255,1)
            if not update(self.hwnd,None,ref(target),ref(size),s.dc,ref(start),0,ref(blend),2):
                raise ct.WinError(ct.get_last_error())
            self.bring_up()
        finally:
            s.close()
