import unittest
from desktop_mode import desktop_class, foreground_kind, companion_visible

class DesktopVisibilityTests(unittest.TestCase):
    def test_desktop_shell(self):
        for name in ['Progman','WorkerW','SHELLDLL_DefView','SysListView32']:
            self.assertTrue(desktop_class(name))
            self.assertEqual(foreground_kind(name),'desktop')
        self.assertEqual(foreground_kind('unknown',is_shell=True),'desktop')

    def test_known_browsers(self):
        for exe in ['CHROME.EXE','msedge.exe','brave.exe','vivaldi.exe','opera.exe','arc.exe']:
            self.assertEqual(foreground_kind('Chrome_WidgetWin_1','C:/Program Files/Browser/'+exe),'app')
        self.assertEqual(foreground_kind('MozillaWindowClass','firefox.exe'),'app')

    def test_regular_apps_are_visible(self):
        for cls,exe in [('CabinetWClass','explorer.exe'),('OpusApp','WINWORD.EXE'),('XLMAIN','EXCEL.EXE'),
                        ('Notepad','notepad.exe'),('Chrome_WidgetWin_1','Code.exe'),
                        ('TkTopLevel','python.exe'),('ApplicationFrameWindow','ApplicationFrameHost.exe')]:
            self.assertEqual(foreground_kind(cls,exe),'app')

    def test_unknown_and_system_ui_stay_hidden(self):
        for cls,exe in [('Notepad',''),('','notepad.exe'),('Unknown','unidentified'),('Shell_TrayWnd','explorer.exe')]:
            self.assertEqual(foreground_kind(cls,exe),'other')

    def test_secure_input_desktop_blocks_everything(self):
        self.assertEqual(foreground_kind('Progman','explorer.exe',normal_desktop=False),'other')
        self.assertEqual(foreground_kind('Chrome_WidgetWin_1','chrome.exe',normal_desktop=False),'other')

    def test_lock_login_and_consent_are_hidden_even_on_default_desktop(self):
        for cls,exe in [('Windows.UI.Core.CoreWindow','LockApp.exe'),('#32770','consent.exe'),
                        ('Credential Dialog Xaml Host','CredentialUIBroker.exe'),
                        ('LogonDialog','logonui.exe'),('#32770','Winlogon.exe')]:
            self.assertEqual(foreground_kind(cls,exe),'other')

    def test_app_hide_keeps_desktop(self):
        self.assertTrue(companion_visible('desktop',False))
        self.assertTrue(companion_visible('app',False))
        self.assertTrue(companion_visible('desktop',True))
        self.assertFalse(companion_visible('app',True))
        self.assertFalse(companion_visible('other',False))
        self.assertFalse(companion_visible('other',True))

if __name__=='__main__':unittest.main()
