# Spidey Sense

**A little company for your to-do list.**  ·  v0.4.7

I built this just for fun, out of curiosity and a little spare time: a tiny animated desktop companion that hangs around while you work, then quietly nudges you when it is time to take a break, study, or get something done. Built with Python and Tkinter for Windows.

<p align="center">
  <a href="https://commons.wikimedia.org/wiki/File:SDCC_2012_-_Spider-Man_(7560481778).jpg">
    <img src="https://thumb.wikimedia.org/wikipedia/commons/thumb/6/60/SDCC_2012_-_Spider-Man_%287560481778%29.jpg/960px-SDCC_2012_-_Spider-Man_%287560481778%29.jpg" width="420" alt="Spider-Man cosplay in a classic web-slinging pose">
  </a>
</p>

<p align="center"><sub>Spider-Man cosplay, photographed by <a href="https://commons.wikimedia.org/wiki/File:SDCC_2012_-_Spider-Man_(7560481778).jpg">Pat Loika</a> · <a href="https://creativecommons.org/licenses/by/2.0/">CC BY 2.0</a>. Photo for inspiration, not part of the downloadable app.</sub></p>

## App preview

![Illustrative Spidey Sense preview with a minimalist task manager and an original animated spider mascot](docs/preview.svg)

*Illustrative interface preview, not a screenshot from a live Windows session. This public edition ships the original Web Buddy mascot shown above.*

## What it does

- **Desktop companion:** a small swinging, draggable mascot on the desktop and over regular applications. Click it over an app to hide it over apps, or restore it using the one-click Show Web Buddy button.
- **Simple reminders:** enter a task and a 24-hour time; the app resolves the local date automatically and displays it before scheduling.
- **Quiet notifications:** task-only text follows the companion's head, then disappears after about nine seconds. No spoken alerts or large notification boxes. If the buddy is hidden, text appears at the upper-right corner.
- **Multiple reminders:** add, edit, delete, repeat daily, or snooze by right-clicking a notification. View a history of delivered reminders.
- **Optional local sound:** choose a WAV or MP3 you own or are authorized to use. No song, soundtrack, or sound is bundled.
- **Optional voice input:** use Hindi or English quick-add, either Windows voice typing or an opt-in locally installed multilingual transcription model. Review the extracted task and time before saving.
- **Custom animation:** import a compatible folder of authorized local transparent PNG frames, or restore the built-in original animation.

## Download for Windows

[**⬇ Download Spidey Sense v0.4.7 (ZIP)**](https://raw.githubusercontent.com/yrohitz/Spidey-Sense-/main/downloads/Spidey-Sense-v0.4.7-Windows.zip)

Extract the ZIP, install Python 3 with Tkinter if needed, then double-click `Start-Spidey-Sense.bat`. This package includes the original animated mascot frames, so there is no Git clone or asset generation step.

SHA-256: `e1794f8faa85fad90aa97e901732e3c85427169891857a603bc9fab6e01bd9d0` · 46 automated tests passed. Windows hardware/desktop behavior and audio are not independently verified on every configuration.

## Build from source

**Requirements:** Windows 10/11 and Python 3 with Tkinter. Clone the source and generate the original mascot frames once using Pillow. Afterward, ordinary reminders, mascot animation and local WAV/MP3 playback need no extra runtime packages.

1. Clone or download this repository into a permanent local folder.
2. Generate the original animation from source (one-time setup):

   ```powershell
   py -3 -m pip install Pillow
   py -3 tools/generate_buddy.py
   ```

   The generated PNG frames are ignored by Git to keep this repository source-only.
3. Close any existing public-edition instance, then double-click `Start-Spidey-Sense.bat`, or run:

   ```powershell
   py -3 hero_reminders.py
   ```

4. Enter a task and a time such as `18:30` and click **+ Add task**.
5. Click **Test in 10s**, then minimize the window for a quick local notification test.
6. Keep the app open or minimized and your computer awake for on-time alerts.

### Everyday controls

| Action | How |
|---|---|
| Move companion | Drag the animated mascot |
| Hide only over apps | Click it while over a regular app |
| Restore over apps | Show Web Buddy in the main window or Settings |
| Set next reminder | Task + HH:MM → + Add task |
| Snooze | Right-click alert text → Snooze 5 minutes |
| Optional reminder sound | Settings → Choose WAV / MP3 |
| Change artwork | Settings → Import local animation |

The selected date is shown as Today or Tomorrow. A time that has already passed today schedules tomorrow; the app asks before changing the date if that time passes while you are editing.

### Optional voice input

Open **More** to access natural-language entry and repeat settings. Example: `Remind me to drink water in 10 minutes` or `मुझे 10 मिनट बाद पानी पीने की याद दिलाना`.

Windows voice typing (Win+H) is a separate Microsoft service and may transmit speech depending on Windows settings. For local transcription, run `Setup-Voice.bat` once and approve its explicitly requested package/model download. This optional mode requires 64-bit Python 3.10–3.12 and uses faster-whisper, sounddevice and a tiny multilingual model in a private virtual environment. After setup it runs on-device without fetching the model again. Recognition begins only when you press Speak. There is no spoken reminder output.

### Use your own animation, locally

The bundled animation generator creates Web Buddy, an original geometric spider mascot, using [tools/generate_buddy.py](tools/generate_buddy.py). It does not contain commercial character art.

For artwork you created or have the right to use, prepare a local folder with this format:

```
my-animation/
├── frame-001.png
├── frame-002.png
├── ...
├── anchors.json
└── head-anchors.json
```

- 1–240 consecutively named frames, each a 240×166 transparent 8-bit RGBA PNG.
- `anchors.json`: one x-coordinate (0 ≤ x < 240) for the thread connection in each frame.
- `head-anchors.json`: one `[x, y]` inside each frame marking the head/text attachment point.
- Example for two frames: `[120, 124]` and `[[120, 105], [124, 104]]`.
- Each PNG is limited to 1 MB, with a 40 MB overall limit. The app validates frame headers, dimensions, metadata and transparent decoding; it copies only the required files to its own local storage.

Select **Settings → Import local animation**, choose your authorized folder and confirm. The app never fetches artwork. Select **Restore original** to switch back. Your custom assets remain outside this repository; do not upload artwork you do not have permission to distribute.

## How it works

```
Reminders UI (Tkinter)
   ├── model.py              local scheduling, recurrence, JSON persistence
   ├── desktop_mode.py       safe Windows foreground visibility policy
   ├── alert_mode.py         head-relative placement + native topmost mapping
   ├── buddy_assets.py       bounded local animation validation/import
   ├── reminder_sound.py     optional local Windows multimedia playback
   └── voice_input.py        optional offline multilingual transcription
```

The scheduler checks due items every quarter second while the app runs. Mapping failures are retried instead of dropping tasks, and secure/locked desktops defer delivery. The animation pauses when hidden. Reminder sound is off until explicitly selected. Foreground detection reads the active desktop class and transient process basename, never window titles, document contents, URLs or history.

The public edition saves data in `%LOCALAPPDATA%\HeroRemindersPublic\`, separately from any private personal edition. This directory contains local reminders, preferences, and optional imported user files; it should not be committed or shared. No account, ads, telemetry, or remote task database.

## Testing

```powershell
py -3 -m unittest -v
py -3 -m py_compile hero_reminders.py model.py desktop_mode.py alert_mode.py buddy_assets.py reminder_sound.py simple_ui.py
```

Generate the mascot before running the tests. The automated suite checks scheduling, multilingual parsing, local file handling, foreground classification, compact notification placement, retry behavior and mocked Windows mapping. It is not a substitute for actual Windows visibility, sound, or microphone checks.

**Windows smoke test:**
- [ ] Schedule a short test reminder and minimize the manager.
- [ ] Confirm the companion is visible on desktop and regular applications; drag and hide/restore it.
- [ ] See that a text-only message follows its head and dismisses after around nine seconds.
- [ ] Confirm an imported WAV plays only when a real reminder is due, if configured.
- [ ] Confirm a custom local animation can be imported and the original restored.

## Current limitations

- Windows desktop edition; not a mobile or browser extension.
- The computer must be awake and the app running. Missed due tasks are retried after restarting/unlocking.
- Per-monitor DPI, exotic fullscreen apps, and Windows multimedia/voice configurations may vary.
- Local voice recognition is optional; accuracy depends on language, accent, and microphone.
- This is a playful personal experiment, not a production alarm or accessibility service.

## Artwork, dependencies & rights

The mascot generator and preview in this public source tree are original generic mascot art or original interface illustration. No copyrighted character images, source clips, commercial audio, or personal reminders are included. The original sprite generator uses Pillow only when regenerating assets; Pillow is not bundled. Optional third-party voice dependencies are installed separately under their own licenses. This project is independent and unaffiliated with any entertainment or superhero franchise. Use and redistribute only imagery and audio for which you have appropriate rights.

---

> 🕷️ **“With great power comes great responsibility.”**
