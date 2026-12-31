"""Optional local multilingual voice input.

Run one explicit setup after installing Python 3.10–3.12:
    python -m pip install faster-whisper sounddevice numpy
    python voice_input.py --setup

Setup downloads a ~75 MB multilingual model; recognition subsequently reads
only the installed local model and records only after the Listen button.
No recording leaves the computer; no permanent audio file is created.
"""
from pathlib import Path
import os, threading, importlib.util, sys

MODEL_DIR=Path(os.getenv("LOCALAPPDATA") or str(Path.home()/".local"/"share"))/"HeroRemindersPublic"/"voice"/"whisper-tiny"
REPO="Systran/faster-whisper-tiny"
MODEL_FILES=("model.bin","tokenizer.json","config.json","vocabulary.txt")
# Prevent library telemetry on both setup and inference; microphone data is never uploaded.
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY","1")
os.environ.setdefault("ORT_DISABLE_TELEMETRY","1")
_LOCK=threading.Lock()
_MODEL=None

def setup_hint():
    return ("Optional private voice setup: first run the supplied voice setup command "
            "(run Setup-Voice.bat, or pip install faster-whisper sounddevice numpy; then python voice_input.py --setup), "
            "which downloads the tiny multilingual model once. "
            "Afterward press Listen and speak Hindi, English or Hinglish. "
            "You can also click the text field and press Win+H; Windows voice typing may require internet.")

def packages_ready():
    try:return all(importlib.util.find_spec(n) is not None for n in ("faster_whisper","sounddevice","numpy"))
    except (ImportError,ValueError):return False

def model_ready():
    try:return all((MODEL_DIR/f).is_file() and (MODEL_DIR/f).stat().st_size>0 for f in MODEL_FILES)
    except OSError:return False

def voice_ready():
    return packages_ready() and model_ready()

def setup():
    """Only called by an explicit user-invoked setup, never on Listen."""
    try:from huggingface_hub import snapshot_download
    except ImportError as exc:raise RuntimeError("Install the optional voice packages first.") from exc
    MODEL_DIR.mkdir(parents=True,exist_ok=True)
    snapshot_download(repo_id=REPO,local_dir=str(MODEL_DIR),
                      allow_patterns=[*MODEL_FILES,"preprocessor_config.json"])
    if not model_ready():raise RuntimeError("Model download incomplete. Run setup again.")
    print("Local multilingual voice model is ready.")

def _get_model():
    global _MODEL
    if not model_ready():
        raise RuntimeError("Local multilingual voice model isn't set up yet. "+setup_hint())
    if _MODEL is None:
        # Every required asset, including tokenizer, is already present; forbid hub access.
        os.environ["HF_HUB_OFFLINE"]="1"
        from faster_whisper import WhisperModel
        _MODEL=WhisperModel(str(MODEL_DIR),device="cpu",compute_type="int8",local_files_only=True)
    return _MODEL

def listen(language="auto",seconds=8,progress=None):
    """Record one bounded microphone clip (1–15 s), transcribe on-device, return text.

    Call only on an explicit microphone click. Use a worker thread and marshal
    progress callbacks to the UI thread. Raises RuntimeError, never saves audio.
    """
    if not packages_ready():raise RuntimeError("Optional voice packages aren't installed. "+setup_hint())
    if not model_ready():raise RuntimeError("Local voice model isn't set up. "+setup_hint())
    try:seconds=float(seconds)
    except (TypeError,ValueError) as exc:raise RuntimeError("Recording duration must be 1–15 seconds.") from exc
    if not 1<=seconds<=15:raise RuntimeError("Recording duration must be 1–15 seconds.")
    lang=str(language).strip().casefold()
    lang={"hindi":"hi","english":"en","hinglish":None,"auto":None,"automatic":None,"hi":"hi","en":"en"}.get(lang,lang)
    if lang not in (None,"hi","en"):raise RuntimeError("Choose Hindi, English, Hinglish or Auto.")
    if not _LOCK.acquire(blocking=False):raise RuntimeError("A voice recording is already in progress.")
    callback=progress if callable(progress) else lambda _message:None
    try:
        import sounddevice as sd
        import numpy as np
        callback("Preparing local speech model…")
        model=_get_model()
        callback(f"Listening for {seconds:g} seconds…")
        # Record only in memory. sounddevice opens this stream for the bounded sample count.
        # Some Windows drivers expose only their native sample rate.
        rate=16000
        try:sd.check_input_settings(samplerate=rate,channels=1,dtype="float32")
        except sd.PortAudioError:
            rate=int(sd.query_devices(kind="input")["default_samplerate"])
            sd.check_input_settings(samplerate=rate,channels=1,dtype="float32")
        try:
            audio=sd.rec(round(seconds*rate),samplerate=rate,channels=1,dtype="float32")
            sd.wait()
        finally:sd.stop()
        audio=np.asarray(audio,dtype=np.float32).reshape(-1)
        if rate!=16000 and audio.size:
            audio=np.interp(np.arange(round(audio.size*16000/rate))*rate/16000,
                            np.arange(audio.size),audio).astype(np.float32)
        if audio.size==0 or float(np.sqrt(np.mean(audio*audio)))<0.0005:
            raise RuntimeError("No speech heard. Check microphone permissions and input volume.")
        callback("Transcribing locally…")
        segments,_=model.transcribe(audio,language=lang,beam_size=1,task="transcribe",
                                     vad_filter=True,condition_on_previous_text=False)
        text=" ".join(s.text.strip() for s in segments).strip()
        if not text:raise RuntimeError("Couldn't hear a clear command. Try again, or type it.")
        return text
    except RuntimeError:raise
    except Exception as exc:
        raise RuntimeError(f"Voice input couldn't start or transcribe: {exc}. Check microphone access and setup.") from exc
    finally:_LOCK.release()

if __name__=="__main__":
    if sys.argv[1:]==["--setup"]:
        try:setup()
        except Exception as exc:print(f"Setup failed: {exc}",file=sys.stderr);sys.exit(1)
    else:print(setup_hint())
