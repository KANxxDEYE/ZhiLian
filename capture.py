import asyncio
import ctypes as c
from ctypes import wintypes as w
import os
import threading

from PIL import Image
from windows_capture import WindowsCapture
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat
from winrt.windows.storage.streams import DataWriter

u = c.windll.user32
u.SetProcessDpiAwarenessContext(c.c_void_p(-4))
u.WindowFromPoint.restype = u.GetAncestor.restype = u.GetForegroundWindow.restype = w.HWND
u.WindowFromPoint.argtypes = [w.POINT]
u.GetAncestor.argtypes = [w.HWND, w.UINT]


def windows():
    result = {}

    @c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def visit(hwnd, _):
        title = c.create_unicode_buffer(512)
        pid = w.DWORD()
        u.GetWindowThreadProcessId(hwnd, c.byref(pid))
        if u.IsWindowVisible(hwnd) and pid.value != os.getpid() and u.GetWindowTextW(hwnd, title, 512):
            result[f"{title.value}  [{hwnd}]"] = hwnd
        return True

    u.EnumWindows(visit, 0)
    return result


def grab(hwnd):
    if not u.IsWindowVisible(hwnd) or u.IsIconic(hwnd):
        raise ValueError("窗口已关闭或最小化。")
    cap = WindowsCapture(cursor_capture=False, window_hwnd=hwnd)
    ready = threading.Event()
    images = []

    @cap.event
    def on_frame_arrived(frame, capture_control):
        if not ready.is_set():
            images.append(Image.frombytes("RGB", (frame.width, frame.height),
                                          frame.frame_buffer.tobytes(), "raw", "BGRX"))
            ready.set()
        capture_control.stop()

    @cap.event
    def on_closed():
        ready.set()

    control = cap.start_free_threaded()
    if not ready.wait(5):
        control.stop()
    else:
        control.wait()
    if not images:
        raise ValueError("WGC 未取得画面，请确认窗口允许捕获。")
    return images[0]


async def recognize(image, locations=False):
    if locations=="bounds" and image.height>3600:
        # OCR overlapping native-scale slices so long questions stay legible.
        lines=[]
        for top in range(0,image.height,2000):
            y0=max(0,top-100)
            chunk=image.crop((0,y0,image.width,min(top+2100,image.height)))
            for text,x,y,l,t,r,b in await recognize(chunk,"bounds"):
                if top<=y+y0<top+2000:
                    lines.append((text,x,y+y0,l,t+y0,r,b+y0))
        return lines
    engine = OcrEngine.try_create_from_user_profile_languages()
    if not engine:
        raise ValueError("请安装 Windows OCR 语言包。")
    width, height = image.size
    image = image.copy()
    if max(image.size) <= 1400:
        image = image.resize((image.width*2, image.height*2), Image.Resampling.LANCZOS)
    image.thumbnail((4096, 4096))
    writer = DataWriter()
    writer.write_bytes(image.convert("RGBA").tobytes("raw", "BGRA"))
    with SoftwareBitmap(BitmapPixelFormat.BGRA8, *image.size) as bitmap:
        bitmap.copy_from_buffer(writer.detach_buffer())
        result = await engine.recognize_async(bitmap)
        lines = []
        for line in result.lines:
            text = "".join(word.text for word in line.words)
            if locations and line.words:
                r = line.words[0].bounding_rect
                point = (text, round((r.x+r.width/2)*width/image.width), round((r.y+r.height/2)*height/image.height))
                if locations == "bounds":
                    rects = [w.bounding_rect for w in line.words]
                    point += (round(min(t.x for t in rects)*width/image.width),
                              round(min(t.y for t in rects)*height/image.height),
                              round(max(t.x+t.width for t in rects)*width/image.width),
                              round(max(t.y+t.height for t in rects)*height/image.height))
                lines.append(point)
            elif not locations:
                lines.append(text)
        return lines if locations else "\n".join(lines)


def ocr(image):
    return asyncio.run(recognize(image))


def guard(hwnd):
    if u.GetForegroundWindow() != hwnd or u.IsIconic(hwnd):
        raise ValueError("目标窗口不在前台，已停止。")


def position(hwnd, size, xy):
    guard(hwnd)
    rect = w.RECT()
    if c.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, c.byref(rect), c.sizeof(rect)):
        raise ValueError("无法定位窗口。")
    if (rect.right-rect.left, rect.bottom-rect.top) != size:
        raise ValueError("窗口边界与截图不一致，请重新标定。")
    pt = w.POINT(rect.left+xy[0], rect.top+xy[1])
    child = u.WindowFromPoint(pt)
    if not child or u.GetAncestor(child, 2) != hwnd:
        raise ValueError("点击位置被遮挡。")
    client = w.RECT()
    if not u.ScreenToClient(child, c.byref(pt)) or not u.GetClientRect(child, c.byref(client)) or not u.PtInRect(c.byref(client), pt):
        raise ValueError("标记超出客户区。")
    if not u.SetCursorPos(rect.left+xy[0], rect.top+xy[1]):
        raise ValueError("无法移动鼠标。")
    guard(hwnd)
    actual = w.POINT()
    if not u.GetCursorPos(c.byref(actual)) or u.WindowFromPoint(actual) != child or (actual.x, actual.y) != (rect.left+xy[0], rect.top+xy[1]):
        raise ValueError("点击目标已变化。")
    if u.GetAsyncKeyState(0x77) & 0x8000:
        raise ValueError("已停止。")


def wheel(hwnd, size, xy, direction):
    position(hwnd, size, xy)
    if any(u.GetAsyncKeyState(k) & 0x8000 for k in (16,17,18)):
        raise ValueError("请松开 Shift、Ctrl 或 Alt。")
    u.mouse_event(0x800, 0, 0, -120*direction, 0)


def click(hwnd, size, xy):
    position(hwnd, size, xy)
    u.mouse_event(2, 0, 0, 0, 0)
    u.mouse_event(4, 0, 0, 0, 0)





def viewport(hwnd, size):
    """Map the visible browser renderer or native client to WGC pixels."""
    outer = w.RECT()
    if c.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, c.byref(outer), c.sizeof(outer)):
        raise ValueError("无法定位窗口边界。")
    def area(h):
        rect = w.RECT()
        pt = w.POINT()
        if not u.GetClientRect(h,c.byref(rect)) or not u.ClientToScreen(h,c.byref(pt)):
            return (0,0,0,0)
        x,y=pt.x-outer.left,pt.y-outer.top
        return max(0,x),max(0,y),min(size[0],x+rect.right),min(size[1],y+rect.bottom)
    renders=[]
    @c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def visit(h,_):
        name=c.create_unicode_buffer(150)
        u.GetClassNameW(h,name,150)
        if name.value=="Chrome_RenderWidgetHostHWND" and u.IsWindowVisible(h):
            renders.append(area(h))
        return True
    u.EnumChildWindows(hwnd,visit,0)
    client=area(hwnd)
    valid=[r for r in renders if r[2]-r[0]>size[0]*.45 and r[3]-r[1]>size[1]*.35]
    x,y,r,b=max(valid,key=lambda a:(a[2]-a[0])*(a[3]-a[1])) if valid else client
    if r-x<180 or b-y<150:
        raise ValueError("窗口过小，请放大题目窗口。")
    return x+2,y+2,r-(20 if valid else 2),b-2
