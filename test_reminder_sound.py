import tempfile
from pathlib import Path
import wave
import unittest
from unittest.mock import patch
from reminder_sound import validate_sound, import_sound,sound_path,SoundPlayer

class SoundTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.source=self.root/'test.wav'
        # Silence-only synthetic fixture for WAV structure validation; no music.
        with wave.open(str(self.source),'wb') as f:
            f.setnchannels(1);f.setsampwidth(2);f.setframerate(8000);f.writeframes(b'\0'*1600)
    def tearDown(self):self.temp.cleanup()
    def test_local_import(self):
        self.assertEqual(validate_sound(self.source),'.wav')
        dest=self.root/'saved'
        self.assertEqual(import_sound(self.source,dest),'reminder.wav')
        self.assertEqual(sound_path(dest,'reminder.wav').read_bytes(),self.source.read_bytes())
        self.assertIsNone(sound_path(dest,'../../test.wav'))
    def test_bad_import_keeps_old(self):
        dest=self.root/'saved'
        import_sound(self.source,dest)
        bad=self.root/'bad.wav';bad.write_bytes(b'invalid'+b'0'*32)
        with self.assertRaises(ValueError):import_sound(bad,dest)
        self.assertEqual((dest/'reminder.wav').read_bytes(),self.source.read_bytes())
    def test_extension_and_signature(self):
        bad=self.root/'bad.mp3';bad.write_bytes(b'RIFF'+b'0'*32)
        with self.assertRaises(ValueError):validate_sound(bad)
        txt=self.root/'audio.exe';txt.write_bytes(b'ID3'+b'0'*32)
        with self.assertRaises(ValueError):validate_sound(txt)
    def test_playback_command_sequence_mock(self):
        player=SoundPlayer()
        with patch('reminder_sound.sys.platform','win32'),patch.object(player,'_mci') as mci:
            player.play(self.source)
            self.assertTrue(player.active)
            player.stop()
            self.assertFalse(player.active)
            commands=[c.args[0] for c in mci.call_args_list]
            self.assertTrue(commands[0].startswith('open "'))
            self.assertEqual(commands[1],'play HeroReminderSound')
            self.assertEqual(commands[2],'close HeroReminderSound')

if __name__=='__main__':unittest.main()
