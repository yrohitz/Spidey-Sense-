import unittest
from unittest.mock import Mock,patch
from hero_reminders import App
from desktop_mode import controller

class RestoreTests(unittest.TestCase):
    def app(self):
        a=App.__new__(App)
        a.companion_enabled=Mock()
        a.apps_enabled=Mock()
        a.status=Mock()
        a.sync_companion=Mock()
        a._save_companion=Mock()
        return a

    def test_restore_sets_both_toggles_and_syncs(self):
        a=self.app()
        a.restore_companion()
        a.companion_enabled.set.assert_called_once_with(True)
        a.apps_enabled.set.assert_called_once_with(True)
        a.sync_companion.assert_called_once()

    def test_reenable_from_settings_restores_master(self):
        a=self.app()
        a.apps_enabled.get.return_value=True
        a.apps_visibility(True)
        a.companion_enabled.set.assert_called_once_with(True)
        a.sync_companion.assert_called_once()

    def test_hide_over_apps_does_not_disable_desktop(self):
        a=self.app()
        a.apps_enabled.get.return_value=False
        a.apps_visibility(False)
        a.companion_enabled.set.assert_not_called()
        a.sync_companion.assert_not_called()
        a._save_companion.assert_called_once()

    def test_native_restore_reacquires_wrapper_and_detaches_owner(self):
        widget=Mock()
        widget.winfo_id.return_value=7
        user=Mock()
        kernel=Mock()
        user.GetAncestor.return_value=8
        user.GetWindowLongPtrW.side_effect=lambda hwnd,index:99 if index==-8 else 0
        user.OpenInputDesktop.return_value=11
        def desktop_name(handle,idx,buf,size,needed):
            buf.value='Default'
            return True
        user.GetUserObjectInformationW.side_effect=desktop_name
        user.IsWindowVisible.return_value=True
        user.SetWindowPos.return_value=True
        with patch('desktop_mode.sys.platform','win32'),patch('desktop_mode.ctypes.WinDLL',side_effect=lambda name,**kwargs:user if name=='user32' else kernel,create=True):
            _,show,visible=controller(widget)
            user.GetAncestor.return_value=10
            self.assertTrue(show(True))
            user.SetWindowLongPtrW.assert_any_call(10,-8,0)
            user.ShowWindow.assert_called_with(10,4)
            self.assertEqual(user.SetWindowPos.call_args.args[-1],0x53)
            self.assertTrue(visible())
            user.IsWindowVisible.return_value=False
            self.assertFalse(visible())
            with self.assertRaises(OSError):show(True)

if __name__=='__main__':unittest.main()
