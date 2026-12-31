"""Controller tests using fake widgets; actual Windows rendering still manual QA."""
import unittest
from unittest.mock import Mock,patch
from datetime import datetime,timedelta
from hero_reminders import App,parse_due_input
from model import new_task

class FakeWidget:
    def __init__(self,*args,**kwargs):
        self.callbacks={}
        self.commands={}
        self.gone=False
        self.position=''
        self.children=[];self.config=dict(kwargs);self.text_items=[]
        if args and hasattr(args[0],'children'):args[0].children.append(self)
    def winfo_screenwidth(self):return 1280
    def winfo_screenheight(self):return 720
    def geometry(self,value):self.position=value
    def withdraw(self):pass
    def overrideredirect(self,*args):pass
    def attributes(self,*args):pass
    def wm_attributes(self,*args):self.transparent=args
    def configure(self,**kwargs):self.config.update(kwargs)
    def update_idletasks(self):pass
    def create_text(self,*args,**kwargs):
        self.text_items.append((args,kwargs))
        return len(self.text_items)
    def bbox(self,tag):return (3,3,145,24)
    def tag_bind(self,*args):pass
    def pack(self,**kwargs):pass
    def bind(self,*args):pass
    def add_command(self,**kwargs):self.commands[kwargs['label']]=kwargs['command']
    def deiconify(self):pass
    def lift(self):pass
    def after(self,ms,callback):
        self.callbacks[ms]=callback
        return ms
    def after_cancel(self,handle):self.callbacks.pop(handle,None)
    def destroy(self):self.gone=True

class PopupTests(unittest.TestCase):
    def app(self):
        a=App.__new__(App)
        a.root=FakeWidget();a.active=None;a.alerts={}
        a.state={'tasks':[],'history':[]};a.edit_id=None
        a.status=Mock();a.refresh=Mock();a.play_reminder_sound=Mock();a.stop_reminder_sound=Mock()
        return a
    @patch('hero_reminders.save')
    @patch.multiple('hero_reminders.tk',Toplevel=FakeWidget,Frame=FakeWidget,Label=FakeWidget,Menu=FakeWidget,Canvas=FakeWidget)
    def test_due_is_small_delivered_once_and_auto_dismisses(self,fake_save):
        a=self.app()
        t=new_task('Drink water',datetime.now()-timedelta(seconds=1),'Web Buddy','Once')
        a.state['tasks']=[t]
        a.popup(t)
        w=a.alerts[t['id']]
        self.assertEqual(w.alert_size,(149,28))
        self.assertIn('149x28',w.position)
        self.assertEqual(w.config['bg'],'#010203')
        canvas=w.children[0]
        self.assertEqual(canvas.config['highlightthickness'],0)
        self.assertEqual(len(canvas.text_items),9)
        self.assertEqual(canvas.text_items[-1][1]['fill'],'#ffffff')
        self.assertIn(9000,w.callbacks)
        self.assertEqual(a.play_reminder_sound.call_count,1)
        a.popup(t) # repeated polling should not create another card or sound
        self.assertEqual(a.play_reminder_sound.call_count,1)
        w.callbacks[9000]()
        self.assertTrue(w.gone)
        self.assertFalse(a.alerts)
        self.assertFalse(a.state['tasks'])
        self.assertEqual(a.state['history'][0]['title'],'Drink water')
        a.stop_reminder_sound.assert_called_once()
        fake_save.assert_called_once()
    @patch('hero_reminders.save')
    @patch.multiple('hero_reminders.tk',Toplevel=FakeWidget,Frame=FakeWidget,Label=FakeWidget,Menu=FakeWidget,Canvas=FakeWidget)
    def test_preview_silent_and_concurrent_cards(self,fake_save):
        a=self.app();a.preview()
        preview=a.alerts['preview']
        a.play_reminder_sound.assert_not_called()
        t=new_task('Walk',datetime.now(),'Web Buddy','Once');a.state['tasks']=[t]
        a.popup(t)
        self.assertNotEqual(a.alerts[t['id']].position,preview.position)
        preview.callbacks[9000]()
        self.assertIn(t['id'],a.alerts)
        a.stop_reminder_sound.assert_not_called()
        a.alerts[t['id']].callbacks[9000]()
        a.stop_reminder_sound.assert_called_once()
        self.assertEqual(len(a.state['history']),1)
    @patch('hero_reminders.show_alert')
    @patch('hero_reminders.sys.platform','win32')
    @patch.multiple('hero_reminders.tk',Toplevel=FakeWidget,Frame=FakeWidget,Label=FakeWidget,Menu=FakeWidget,Canvas=FakeWidget)
    def test_windows_color_key_has_no_card(self,native_show):
        a=self.app();a.preview();w=a.alerts['preview']
        self.assertEqual(w.transparent,('-transparentcolor','#010203'))
        self.assertEqual(w.children[0].config['bg'],'#010203')
        self.assertEqual(len(w.children[0].text_items),9)
        native_show.assert_called_once_with(w)
        a.play_reminder_sound.assert_not_called()
    def test_short_time(self):
        now=datetime(2026,12,31,11,0)
        self.assertEqual(parse_due_input('11:15',now),datetime(2026,12,31,11,15))
        self.assertEqual(parse_due_input('10:15',now),datetime(2027,1,1,10,15))
        self.assertEqual(parse_due_input('2026-12-31 12:15',now),datetime(2026,12,31,12,15))

if __name__=='__main__':unittest.main()
