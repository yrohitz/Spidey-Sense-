"""Import one user-provided local reminder sound; Windows MCI playback, no network."""
import os
import shutil
import sys
import wave
from pathlib import Path

MAX_SIZE=20*1024*1024
SUPPORTED_SUFFIXES={'.wav','.mp3'}

def validate_sound(path):
    path=Path(path)
    suffix=path.suffix.casefold()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError('Choose a WAV or MP3 file.')
    size=path.stat().st_size
    if not 16<=size<=MAX_SIZE:
        raise ValueError('Choose a nonempty audio file under 20 MB.')
    with path.open('rb') as f:
        header=f.read(16)
    if suffix=='.wav':
        if header[:4]!=b'RIFF' or header[8:12]!=b'WAVE':
            raise ValueError('This is not a WAV audio file.')
        # Validate standard uncompressed or PCM data without external codecs.
        try:
            with wave.open(str(path),'rb') as w:
                if w.getnframes()<=0 or w.getframerate()<=0:
                    raise ValueError('WAV file contains no playable frames.')
        except (wave.Error,EOFError) as exc:
            raise ValueError('Use a standard PCM WAV file.') from exc
    else:
        is_id3=header[:3]==b'ID3'
        sync=(header[0]==0xff and header[1]&0xe0==0xe0 and header[1]&0x06!=0)
        if not (is_id3 or sync):
            raise ValueError('This is not an MP3 audio file.')
    return suffix

def import_sound(source,directory):
    """Return stable copied filename; retain earlier files on validation failure."""
    source=Path(source)
    suffix=validate_sound(source)
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    dest=directory/('reminder'+suffix)
    pending=directory/('reminder.pending'+suffix)
    try:
        shutil.copyfile(source,pending)
        validate_sound(pending)
        os.replace(pending,dest)
    finally:
        if pending.exists():
            try:pending.unlink()
            except OSError:pass
    return dest.name

def sound_path(directory,filename):
    if filename not in {'reminder.wav','reminder.mp3'}:return None
    path=Path(directory)/filename
    return path if path.is_file() else None

class SoundPlayer:
    """Bounded, asynchronous local playback; caller schedules stop."""
    def __init__(self):
        self.alias='HeroReminderSound'
        self.active=False
        self._dll=None

    def _mci(self,command):
        import ctypes
        from ctypes import wintypes
        if self._dll is None:
            self._dll=ctypes.WinDLL('winmm',use_last_error=True)
            self._dll.mciSendStringW.argtypes=[wintypes.LPCWSTR,wintypes.LPWSTR,wintypes.UINT,wintypes.HWND]
            self._dll.mciSendStringW.restype=wintypes.DWORD
        code=self._dll.mciSendStringW(command,None,0,None)
        if code:
            raise OSError(f'Windows could not play the local audio (code {code}).')

    def play(self,path):
        self.stop()
        if sys.platform!='win32':
            raise OSError('Reminder audio playback requires Windows.')
        path=Path(path).resolve()
        if not path.is_file() or '"' in str(path) or '\n' in str(path) or '\r' in str(path):
            raise ValueError('Local reminder sound is unavailable.')
        validate_sound(path)
        typ='waveaudio' if path.suffix.casefold()=='.wav' else 'mpegvideo'
        self._mci(f'open "{path}" type {typ} alias {self.alias}')
        self.active=True
        try:self._mci(f'play {self.alias}')
        except OSError:
            self.stop();raise

    def stop(self):
        if not self.active:return
        try:self._mci(f'close {self.alias}')
        except OSError:pass
        finally:self.active=False
