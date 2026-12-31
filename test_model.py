import unittest,tempfile
from pathlib import Path
from model import *
class TestReminders(unittest.TestCase):
 def setUp(self): self.now=datetime(2026,12,31,10,0)
 def test_relative(self):
  for unit,n in [('seconds',1),('minutes',60),('hours',3600),('days',86400)]:
   self.assertEqual(parse_command(f'Remind me to drink water in 5 {unit}',self.now),('drink water',self.now+timedelta(seconds=5*n),'Once'))
 def test_spoken(self):
  self.assertEqual(parse_command('Remind me to study in twenty five minutes',self.now)[1],self.now+timedelta(minutes=25))
 def test_daily(self):
  self.assertEqual(parse_command('study every day at 7 PM',self.now),('study',self.now.replace(hour=19),'Daily'))
 def test_tomorrow(self):
  self.assertEqual(parse_command('Remind me to study at 7 PM tomorrow',self.now)[1],datetime(2027,1,1,19))
  self.assertEqual(parse_command('study tomorrow at 7 PM',self.now)[1],datetime(2027,1,1,19))
 def test_invalid(self):
  for c in ['water','study at 99 PM','study today at 8 AM','task in 0 minutes','task in 9999 days']:
   with self.assertRaises(ValueError):parse_command(c,self.now)
 def test_persist_snooze_done(self):
  t=new_task('water',self.now,'Web Buddy','Once');s={'tasks':[t],'history':[]}
  self.assertEqual(ready(s,self.now),[t])
  finish(s,t,self.now,5);self.assertEqual(ready(s,self.now),[])
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'data.json';save(p,s);self.assertEqual(load(p),s)
  finish(s,t,self.now+timedelta(minutes=5));self.assertEqual(s['tasks'],[]);self.assertEqual(s['history'][0]['title'],'water')
 def test_recurrence(self):
  t=new_task('study',self.now,'Web Buddy','Daily');s={'tasks':[t],'history':[]}
  finish(s,t,self.now,5);finish(s,t,self.now+timedelta(minutes=5))
  self.assertEqual(t['due'],(self.now+timedelta(days=1)).isoformat(timespec='seconds'))
 def test_queue(self):
  a=new_task('later',self.now+timedelta(minutes=2),'Web Buddy','Once')
  b=new_task('now',self.now,'Web Buddy','Once')
  self.assertEqual(ready({'tasks':[a,b]},self.now),[b])


# Multilingual scheduling parser regression cases.
class MultilingualTests(unittest.TestCase):
 def setUp(self):
  self.now=datetime(2026,12,31,10,0)
 def check(self,command,title,due,repeat="Once"):
  self.assertEqual(parse_command(command,self.now),(title,due,repeat))
 def test_hindi_relative(self):
  for command,title,minutes in [
   ("मुझे १० मिनट बाद पानी पीना याद दिलाना","पानी पीना",10),
   ("१५ मिनट में पढ़ाई शुरू करो","पढ़ाई शुरू करो",15),
   ("मुझे दो घंटे बाद कॉल करना याद दिलाओ","कॉल करना",120),
   ("मुझे आधे घंटे बाद चाय पीना याद दिला देना","चाय पीना",30),
   ("दस मिनट के बाद मुझे पानी पीना याद दिलाना","पानी पीना",10),
   ("मुझे पाँच मिनट में पानी पीने की याद दिला देना","पानी पीने",5),
   ("मुझे याद दिलाना कि 5 मिनट बाद पानी पीना","पानी पीना",5),
   ("मुझे 1.5 घंटे बाद नाश्ता याद दिलाना","नाश्ता",90),
  ]:
   with self.subTest(command=command):
    self.check(command,title,self.now+timedelta(minutes=minutes))
 def test_hindi_clock(self):
  for command,title,hour,minute,offset,repeat in [
   ("कल शाम सात बजे पढ़ाई याद दिलाओ","पढ़ाई",19,0,1,"Once"),
   ("कल सुबह ०७:३० बजे मीटिंग","मीटिंग",7,30,1,"Once"),
   ("हर दिन सुबह आठ बजे मुझे व्यायाम याद दिलाना","व्यायाम",8,0,1,"Daily"),
   ("हर सुबह सात बजे योग","योग",7,0,1,"Daily"),
   ("शाम को सात बजे पानी पीना","पानी पीना",19,0,0,"Once"),
   ("शाम साढ़े सात बजे पढ़ाई","पढ़ाई",19,30,0,"Once"),
   ("सुबह सात बजकर तीस मिनट पानी पीना","पानी पीना",7,30,1,"Once"),
   ("शाम सात बजकर 15 मिनट पढ़ाई","पढ़ाई",19,15,0,"Once"),
   ("रात 1 बजे कॉल","कॉल",1,0,1,"Once"),
   ("आज शाम 7:15 बजे पढ़ाई","पढ़ाई",19,15,0,"Once"),
   ("पानी पीना 19:30","पानी पीना",19,30,0,"Once"),
  ]:
   with self.subTest(command=command):
    self.check(command,title,self.now.replace(hour=hour,minute=minute)+timedelta(days=offset),repeat)
 def test_hinglish(self):
  for cmd,title,time,repeat in [
   ("mujhe paani peena yaad dilao 10 minute baad","paani peena",self.now+timedelta(minutes=10),"Once"),
   ("mujhe kal sham saat baje meeting yaad dilao","meeting",self.now.replace(hour=19)+timedelta(days=1),"Once"),
   ("kal subah 7 baje gym","gym",self.now.replace(hour=7)+timedelta(days=1),"Once"),
   ("har subah 7 baje paani pi lena","paani pi lena",self.now.replace(hour=7)+timedelta(days=1),"Daily"),
   ("mujhe 20 min me stretch yaad dila dena","stretch",self.now+timedelta(minutes=20),"Once"),
  ]:
   with self.subTest(command=cmd):self.check(cmd,title,time,repeat)
 def test_english_flexible(self):
  self.check("Remind me in twenty five minutes to stretch","stretch",self.now+timedelta(minutes=25))
  self.check("Remind me to study in half an hour","study",self.now+timedelta(minutes=30))
  self.check("stretch every evening at 7","stretch",self.now.replace(hour=19),"Daily")
 def test_clear_errors(self):
  for command in ["", "मुझे पानी पीना याद दिलाना","water in 0 min","पीना कल","कल 7 बजे पानी पीना","study at 7","today at 7am read","पानी पीना 29:99","मुझे 0 मिनट बाद पानी पीना","study at 99 pm","study in 2 minutes in 3 minutes","next week at 7pm study","read on Monday at 7 pm","कल शाम सात बजे","study at 7pm in 10 minutes"]:
   with self.subTest(command=command),self.assertRaises(ValueError):parse_command(command,self.now)
 def test_no_network_voice_missing_readiness(self):
  import voice_input,unittest.mock
  from pathlib import Path
  with unittest.mock.patch.object(voice_input,"MODEL_DIR",Path("/nonexistent/HeroReminders-test")):
   self.assertFalse(voice_input.model_ready())
   self.assertFalse(voice_input.voice_ready())
   with self.assertRaises(RuntimeError):voice_input.listen("hi")


if __name__=='__main__':unittest.main()
