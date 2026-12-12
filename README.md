# LocalFlow v0.2

Local, free push-to-talk dictation for Windows 11. Hold **Left Win + Ctrl**, speak, release: the text is pasted into the app you were using. Speech recognition runs on your CPU with faster-whisper (`base.en`, int8). No cloud, no API keys.

## Install
```powershell
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```
First launch downloads the Whisper model (~140 MB) from Hugging Face once; after that it loads offline (`local_files_only` first).

## Run
```powershell
.\run.ps1
```
Or with a console for logs: `.venv\Scripts\python main.py`

## Use
- **Hold Left Win + Ctrl** → overlay shows "Listening" with a waveform.
- **Release either key** → "Transcribing" → text pasted at the cursor, previous clipboard text restored.
- **Double-tap Ctrl** → hands-free recording (small pulsing dot in the pill). **Tap Ctrl once** to stop and paste.
- **Esc** while recording → cancel.
- Tray icon → right-click for Settings / Quit (double-click opens Settings).

Settings: `%APPDATA%\LocalFlow\settings.json`. Log: `%APPDATA%\LocalFlow\localflow.log`. Recordings are never saved to disk.

## Layout
```
main.py                     entry, logging, single instance
app/controller.py           hotkey -> record -> transcribe -> paste
app/system/hotkeys.py       low-level hook, push-to-talk, Start-menu suppression
app/system/text_insertion.py clipboard + Ctrl+V, clipboard restore
app/system/windows.py       Win32 focus/key helpers
app/audio/recorder.py       sounddevice capture (16 kHz mono)
app/speech/transcriber.py   faster-whisper engine (swap point for OpenVINO/NPU)
app/ui/overlay.py           non-activating floating pill
app/ui/settings.py, tray.py
assets/localflow.svg        logo source; make_icon.py renders .png/.ico
```

## Testing hooks (dev only)
`LOCALFLOW_ACCEPT_INJECTED=1` lets synthetic Win/Ctrl events drive the hotkey; `LOCALFLOW_TEST_WAV=<file.wav>` replaces mic audio. Used for automated end-to-end tests; never set them for normal use.

## Known limits
- Clipboard restore keeps **text only**; images/files on the clipboard are lost when you dictate.
- Hotkey is fixed (not editable in Settings yet).
- Apps running as Administrator won't receive the paste unless LocalFlow also runs elevated (Windows UIPI).
- Win+Ctrl+<key> system shortcuts (e.g. Win+Ctrl+D) will also start a short recording, which is discarded if under 0.35 s.
