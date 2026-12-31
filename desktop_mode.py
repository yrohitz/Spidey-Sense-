"""Windows desktop/application overlay controller. No window content or activity logging."""
import os
import sys
import ctypes

DESKTOP_CLASSES={'Progman','WorkerW','SHELLDLL_DefView','SysListView32'}
# These surfaces aren't regular app windows. Secure desktop detection below
# independently protects lock/login/UAC, even when an executable isn't available.
SECURE_IMAGES={'logonui.exe','lockapp.exe','winlogon.exe','consent.exe',
               'credentialuibroker.exe','credentialuihost.exe','credwiz.exe',
               'lsass.exe','lsaiso.exe','authui.exe'}
SYSTEM_CLASSES={'Shell_TrayWnd','Shell_SecondaryTrayWnd','NotifyIconOverflowWindow',
                'TaskSwitcherWnd','MultitaskingViewFrame','Credential Dialog Xaml Host'}

def desktop_class(name,is_shell=False):
    return bool(is_shell or name in DESKTOP_CLASSES)

def foreground_kind(name, image='', is_shell=False, normal_desktop=True):
    # If we cannot establish the usual interactive desktop, remain hidden.
    if not normal_desktop:return 'other'
    basename=os.path.basename(image.replace('\\','/')).casefold()
    cls=name.casefold()
    if (basename in SECURE_IMAGES or name in SYSTEM_CLASSES or
            any(word in cls for word in ('credential','consent','logon','lockscreen'))):
        return 'other'
    if desktop_class(name,is_shell):return 'desktop'
    # Any identified regular foreground app is eligible, not just browsers.
    # A class/process lookup failure is unknown and must remain hidden.
    if name and basename.endswith('.exe') and len(basename)>4:return 'app'
    return 'other'

def companion_visible(kind, apps_hidden=False):
    return kind=='desktop' or (kind=='app' and not apps_hidden)

def controller(widget):
    if sys.platform!='win32':return None
    from ctypes import wintypes
    user=ctypes.WinDLL('user32',use_last_error=True)
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    user.GetForegroundWindow.restype=wintypes.HWND
    user.GetShellWindow.restype=wintypes.HWND
    user.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT]
    user.GetAncestor.restype=wintypes.HWND
    user.GetClassNameW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    user.GetClassNameW.restype=ctypes.c_int
    user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowThreadProcessId.restype=wintypes.DWORD
    user.ShowWindow.argtypes=[wintypes.HWND,ctypes.c_int]
    user.IsWindowVisible.argtypes=[wintypes.HWND]; user.IsWindowVisible.restype=wintypes.BOOL
    user.SetWindowPos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]
    user.SetWindowPos.restype=wintypes.BOOL
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
    kernel.QueryFullProcessImageNameW.restype=wintypes.BOOL
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    kernel.CloseHandle.restype=wintypes.BOOL
    user.OpenInputDesktop.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    user.OpenInputDesktop.restype=wintypes.HANDLE
    user.GetUserObjectInformationW.argtypes=[wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(wintypes.DWORD)]
    user.GetUserObjectInformationW.restype=wintypes.BOOL
    user.CloseDesktop.argtypes=[wintypes.HANDLE]
    user.CloseDesktop.restype=wintypes.BOOL

    long_type=ctypes.c_ssize_t
    getter=getattr(user,'GetWindowLongPtrW',user.GetWindowLongW)
    setter=getattr(user,'SetWindowLongPtrW',user.SetWindowLongW)
    getter.argtypes=[wintypes.HWND,ctypes.c_int];getter.restype=long_type
    setter.argtypes=[wintypes.HWND,ctypes.c_int,long_type];setter.restype=long_type
    widget.update_idletasks()
    def wrapper():
        return user.GetAncestor(widget.winfo_id(),2) or widget.winfo_id()

    def prepare(hwnd):
        # Only detach the owner of a top-level HWND, so minimizing the
        # manager does not implicitly hide the character a second time.
        if not getter(hwnd,-16)&0x40000000 and getter(hwnd,-8):
            setter(hwnd,-8,0)
        style=getter(hwnd,-20)
        setter(hwnd,-20,(style|0x08000000|0x00000080)&~0x00040000)

    prepare(wrapper())

    def normal_input_desktop():
        # Only the usual interactive desktop is eligible. UAC/lock/login
        # may be inaccessible or have a different name. Fail closed either way.
        DESKTOP_READOBJECTS=0x0001
        UOI_NAME=2
        hdesktop=user.OpenInputDesktop(0,False,DESKTOP_READOBJECTS)
        if not hdesktop:return False
        try:
            name=ctypes.create_unicode_buffer(256)
            needed=wintypes.DWORD()
            if not user.GetUserObjectInformationW(hdesktop,UOI_NAME,name,ctypes.sizeof(name),ctypes.byref(needed)):
                return False
            return name.value.casefold()=='default'
        finally:user.CloseDesktop(hdesktop)

    # No input focus is taken; this is only a decoration window.
    def visible():
        return bool(user.IsWindowVisible(wrapper()))

    def show(show_it):
        hwnd=wrapper()
        if show_it:
            if not normal_input_desktop():return False
            prepare(hwnd)
            user.ShowWindow(hwnd,4) # SW_SHOWNOACTIVATE
            if not user.SetWindowPos(hwnd,wintypes.HWND(-1),0,0,0,0,0x0010|0x0001|0x0002|0x0040):
                raise OSError('Windows did not restore the companion.')
            if not visible():raise OSError('Windows did not map the companion.')
            return True
        user.ShowWindow(hwnd,0)
        return not visible()

    def current():
        if not normal_input_desktop():return 'other'
        fg=user.GetForegroundWindow()
        if not fg or fg==wrapper():return 'other'
        shell=user.GetShellWindow()
        if fg==shell:return 'desktop'
        buf=ctypes.create_unicode_buffer(256)
        if not user.GetClassNameW(fg,buf,len(buf)):return 'other'
        cls=buf.value
        if desktop_class(cls):return 'desktop'
        if cls in SYSTEM_CLASSES:return 'other'
        # Read only a transient executable basename, never a window's title or
        # contents, document name, URLs or history; failed process query hides.
        pid=wintypes.DWORD()
        user.GetWindowThreadProcessId(fg,ctypes.byref(pid))
        if not pid.value:return 'other'
        p=kernel.OpenProcess(0x1000,False,pid.value)
        if not p:return 'other'
        try:
            n=wintypes.DWORD(32768)
            path=ctypes.create_unicode_buffer(n.value)
            if not kernel.QueryFullProcessImageNameW(p,0,path,ctypes.byref(n)):
                return 'other'
            return foreground_kind(cls,path.value)
        finally:kernel.CloseHandle(p)

    return current,show,visible
