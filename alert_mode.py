"""Placement and explicit non-activating Windows notification visibility."""
import ctypes
import sys

def normal_desktop_available():
    if sys.platform!='win32':return True
    from ctypes import wintypes
    try:
        user=ctypes.WinDLL('user32',use_last_error=True)
        user.OpenInputDesktop.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
        user.OpenInputDesktop.restype=wintypes.HANDLE
        user.GetUserObjectInformationW.argtypes=[wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
        user.GetUserObjectInformationW.restype=wintypes.BOOL
        user.CloseDesktop.argtypes=[wintypes.HANDLE]
        user.CloseDesktop.restype=wintypes.BOOL
        h=user.OpenInputDesktop(0,False,0x0001) # DESKTOP_READOBJECTS
        if not h:return False
        try:
            name=ctypes.create_unicode_buffer(256)
            needed=wintypes.DWORD()
            if not user.GetUserObjectInformationW(h,2,name,ctypes.sizeof(name),ctypes.byref(needed)):
                return False
            return name.value.casefold()=='default'
        finally:user.CloseDesktop(h)
    except Exception:return False

def notification_positions(sw,sh,sizes,head=None,prefer_left=True):
    """Position text-only windows beside the animated head; keep them on screen.

    sizes is a sequence of exact rendered (width,height) bounds. With a visible
    head, align the nearest edge of each line to the mask; stack simultaneous
    reminders without visible card gaps. Otherwise align to the upper right.
    """
    if not sizes:return []
    gap=5
    head_gap=18
    max_width=max(w for w,h in sizes)
    total_height=sum(h for w,h in sizes)+gap*(len(sizes)-1)
    margin=10
    if head:
        hx,hy=head
        left_space=hx-head_gap
        right_space=sw-hx-head_gap
        use_left=prefer_left
        if use_left and left_space<max_width and right_space>=max_width:use_left=False
        if not use_left and right_space<max_width and left_space>=max_width:use_left=True
        if max(left_space,right_space)<max_width:
            use_left=left_space>=right_space
        edge=hx-head_gap if use_left else hx+head_gap
        y=hy-sizes[0][1]/2
    else:
        use_left=True
        edge=sw-margin
        y=margin
    # Center first text at head level; shift just enough to fit stacked lines.
    y=max(0,min(y,max(0,sh-total_height-margin)))
    points=[]
    col=0
    for w,h in sizes:
        if y+h>sh-margin and points:
            col+=1
            y=margin
        offset=col*(max_width+gap) * (-1 if use_left else 1)
        x=edge-w+offset if use_left else edge+offset
        points.append((round(max(0,min(x,max(0,sw-w)))),round(max(0,min(y,max(0,sh-h))))))
        y+=h+gap
    return points

def show_alert(widget):
    """Map an independent notification with explicit no-activate topmost flags.

    A successful Win32 visibility check proves the window is mapped, not that
    every display/driver actually rendered the pixels. Actual Windows QA is needed.
    """
    if sys.platform!='win32':
        widget.deiconify();widget.lift()
        return
    from ctypes import wintypes
    user=ctypes.WinDLL('user32',use_last_error=True)
    user.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT]
    user.GetAncestor.restype=wintypes.HWND
    user.IsWindowVisible.argtypes=[wintypes.HWND]
    user.IsWindowVisible.restype=wintypes.BOOL
    user.ShowWindow.argtypes=[wintypes.HWND,ctypes.c_int]
    user.ShowWindow.restype=wintypes.BOOL
    user.SetWindowPos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]
    user.SetWindowPos.restype=wintypes.BOOL
    long_type=ctypes.c_ssize_t
    getter=getattr(user,'GetWindowLongPtrW',user.GetWindowLongW)
    setter=getattr(user,'SetWindowLongPtrW',user.SetWindowLongW)
    getter.argtypes=[wintypes.HWND,ctypes.c_int];getter.restype=long_type
    setter.argtypes=[wintypes.HWND,ctypes.c_int,long_type];setter.restype=long_type
    widget.update_idletasks()

    def wrapper():
        return user.GetAncestor(widget.winfo_id(),2) or widget.winfo_id()

    def configure(hwnd):
        # Windows hides owned popup windows with their owner when the owner
        # minimizes. Remove only the owner of a genuine top-level wrapper.
        # Never reparent child controls.
        WS_CHILD=0x40000000
        if not getter(hwnd,-16)&WS_CHILD and getter(hwnd,-8):
            setter(hwnd,-8,0) # GWLP_HWNDPARENT is owner for a top-level.
        WS_EX_NOACTIVATE=0x08000000;WS_EX_TOOLWINDOW=0x00000080;WS_EX_APPWINDOW=0x00040000
        style=getter(hwnd,-20)
        setter(hwnd,-20,(style|WS_EX_NOACTIVATE|WS_EX_TOOLWINDOW)&~WS_EX_APPWINDOW)

    configure(wrapper())
    widget.deiconify()
    widget.update_idletasks()
    # Tk may recreate a wrapper while mapping; repeat on the final native HWND.
    hwnd=wrapper();configure(hwnd)
    user.ShowWindow(hwnd,4) # SW_SHOWNOACTIVATE
    flags=0x0010|0x0001|0x0002|0x0040 # NOACTIVATE | NOSIZE | NOMOVE | SHOWWINDOW
    if not user.SetWindowPos(hwnd,wintypes.HWND(-1),0,0,0,0,flags):
        raise OSError('Windows did not raise the notification.')
    if not user.IsWindowVisible(hwnd):
        raise OSError('Windows did not map the notification.')
