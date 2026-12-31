import queue
import unittest
from datetime import datetime,timedelta
from unittest.mock import Mock,patch
from hero_reminders import App,parse_clock_input,resolved_date_text
from alert_mode import notification_positions,show_alert
from model import new_task
import test_app_popup
from test_app_popup import FakeWidget

class AlertRecoveryTests(unittest.TestCase):
    def test_strict_clock_and_date_auto(self):
        now=datetime(2026,12,31,14,24,10)
        self.assertEqual(parse_clock_input('14:25',now),datetime(2026,12,31,14,25))
        self.assertEqual(parse_clock_input('01:00',now),datetime(2027,1,1,1))
        self.assertIn('Tomorrow',resolved_date_text(parse_clock_input('01:00',now),now))
        for text in ('24:00','01:60','1:05','11:0','7 PM','2026-12-31 17:00'):
            with self.assertRaises(ValueError):parse_clock_input(text,now)
    def test_text_next_to_animated_head(self):
        points=notification_positions(1280,720,[(110,28),(150,28)],(1047,205),True)
        self.assertEqual(points[0],(919,191))
        self.assertEqual(points[1],(879,224))
        self.assertEqual(notification_positions(1280,720,[(110,28)])[0],(1160,10))
        self.assertEqual(notification_positions(1280,720,[(110,28)],(38,205),False)[0],(56,191))
    def test_text_follows_head_and_stays_on_screen(self):
        a=test_app_popup.PopupTests().app()
        w=FakeWidget();w.alert_size=(120,24)
        a.alerts={'t':w}
        companion=Mock()
        companion.winfo_exists.return_value=True
        companion.winfo_x.return_value=1016
        companion.winfo_y.return_value=0
        companion.winfo_width.return_value=240
        a.companion_window=companion;a.companion_visible_now=True
        a.companion_head=(30,210);a._layout_alerts();first=w.position
        a.companion_head=(200,220);a._layout_alerts()
        self.assertNotEqual(w.position,first)
        a.companion_visible_now=False;a._layout_alerts()
        self.assertEqual(w.position,'120x24+1150+10')
        for x,y in notification_positions(640,480,[(200,25)]*5,(635,475),True):
            self.assertTrue(0<=x<=440 and 0<=y<=455)
    def test_all_frame_head_anchors(self):
        from pathlib import Path
        import json
        loop=Path(__file__).parent/'assets'/'buddy_loop'
        anchors=json.loads((loop/'head-anchors.json').read_text())
        self.assertEqual(len(anchors),121)
        self.assertEqual(len(anchors),len(list(loop.glob('frame-*.png'))))
        self.assertTrue(all(0<=x<240 and 0<=y<166 for x,y in anchors))
    def test_tick_reschedules_on_error(self):
        a=test_app_popup.PopupTests().app();a.voice_results=queue.Queue()
        a.deliver_due=Mock(side_effect=RuntimeError('simulated callback failure'))
        a.tick()
        self.assertIn(250,a.root.callbacks)
        a.status.set.assert_called()
    @patch('hero_reminders.normal_desktop_available',return_value=True)
    def test_due_processing_does_not_require_manager_visible(self,_desktop):
        a=test_app_popup.PopupTests().app();a.alert_retry={};a.popup=Mock()
        a.root.state=lambda:'iconic'
        now=datetime.now()
        task=new_task('Water',now-timedelta(seconds=2),'Web Buddy','Once')
        future=new_task('Later',now+timedelta(minutes=2),'Web Buddy','Once')
        a.state['tasks']=[task,future]
        a.deliver_due(now)
        a.popup.assert_called_once_with(task)
    @patch('hero_reminders.normal_desktop_available',return_value=False)
    def test_locked_desktop_retains_due_task(self,_desktop):
        a=test_app_popup.PopupTests().app();a.alert_retry={};a.popup=Mock()
        task=new_task('Water',datetime.now()-timedelta(seconds=2),'Web Buddy','Once')
        a.state['tasks']=[task]
        a.deliver_due()
        a.popup.assert_not_called()
        self.assertEqual(a.state['tasks'],[task])
    @patch('hero_reminders.normal_desktop_available',return_value=True)
    @patch('hero_reminders.show_alert',side_effect=OSError('mapping failed'))
    @patch.multiple('hero_reminders.tk',Toplevel=FakeWidget,Frame=FakeWidget,Label=FakeWidget,Menu=FakeWidget,Canvas=FakeWidget)
    def test_mapping_failure_retries_not_consumes(self,_show,_desktop):
        a=test_app_popup.PopupTests().app();a.alert_retry={}
        task=new_task('Water',datetime.now()-timedelta(seconds=2),'Web Buddy','Once')
        a.state['tasks']=[task]
        a.deliver_due()
        self.assertFalse(a.alerts)
        self.assertIn(task['id'],a.alert_retry)
        self.assertEqual(a.state['tasks'],[task])
        a.play_reminder_sound.assert_not_called()
    def test_windows_mapping_flags_and_owner_detach(self):
        widget=FakeWidget();widget.update_idletasks=lambda:None;widget.winfo_id=lambda:7
        user=Mock()
        user.GetAncestor.return_value=8
        def getlong(hwnd,index):
            return 99 if index==-8 else 0
        user.GetWindowLongPtrW.side_effect=getlong
        user.SetWindowPos.return_value=True
        user.IsWindowVisible.return_value=True
        with patch('alert_mode.sys.platform','win32'),patch('alert_mode.ctypes.WinDLL',return_value=user,create=True):
            show_alert(widget)
        user.SetWindowLongPtrW.assert_any_call(8,-8,0)
        user.ShowWindow.assert_called_with(8,4)
        self.assertEqual(user.SetWindowPos.call_args.args[-1],0x53)
        user.IsWindowVisible.assert_called_with(8)

if __name__=='__main__':unittest.main()
