<p align="center"><img src="assets/localflow.png" width="110" alt="LocalFlow logo"></p>

# LocalFlow

Free, local push-to-talk dictation for Windows 11. Hold **Left Win + Ctrl**, speak, let go, and the text is pasted into the app you were using. No cloud transcription, no account, no API key.

> **NPU status: planned, not working yet.** I want LocalFlow to be a dictation app for Windows PCs with an NPU, but v0.2 runs **on the CPU only** and does not use your NPU or GPU. It works on PCs without an NPU too. See [NPU roadmap](#npu-roadmap).

This is an early version (v0.2) that I built for myself. Read [Known issues](#known-issues) before you install it.

## Install

You need Windows 11, [Git](https://git-scm.com/) and [Python 3.14](https://www.python.org/downloads/) (the only version I have tested). In PowerShell:

```powershell
git clone https://github.com/abhiraajr/LocalFlow.git
cd LocalFlow
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Run

```powershell
.\run.ps1
```

LocalFlow has no main window. It runs as an icon in the system tray (look under the **^** arrow on the taskbar).

If PowerShell blocks the script, or you want to see the log in a console, run `.venv\Scripts\python main.py` instead.

The first launch downloads the speech model (`small.en`, about 460 MB) from Hugging Face. After that it loads from your disk. Choosing another model in Settings downloads that one once.

## Use

| Do this | What happens |
|---|---|
| Hold **Left Win + Ctrl** | Records while you hold; a small pill shows a waveform |
| Release either key | Transcribes, pastes at the cursor, then restores your previous clipboard text |
| Press **Esc** while recording | Cancels |
| Double-tap **Ctrl** | Meant to start hands-free recording (tap Ctrl again to stop). **Currently unreliable**, see below |
| Right-click the tray icon | Settings and Quit |

Settings covers the microphone, model, language, sounds, clipboard restore and launch at startup.

## Privacy

- Audio is transcribed on your PC and is never saved to disk.
- **The text of everything you dictate is written in plain text to a log**, along with the titles of the windows you paste into: `%APPDATA%\LocalFlow\localflow.log`. It stays on your PC, but it isn't cleared automatically. Delete it whenever you like (quit LocalFlow first), and don't attach it to a bug report without reading it.
- LocalFlow uses a global keyboard hook to detect its hotkeys. It does not record what you type. The code is in [`app/system/hotkeys.py`](app/system/hotkeys.py).
- The only network use is downloading models from Hugging Face.

## Speed

Measured on one laptop (Intel Core Ultra 7 256V, **CPU**, int8) with a clean 12.2-second synthetic voice clip:

| Model | Time to transcribe |
|---|---|
| `base.en` | 1.4 s |
| `small.en` (default) | 2.2–2.4 s |
| `distil-large-v3` | 7.2 s |
| `large-v3-turbo` | 7.4–7.7 s |

## Known issues

- **Double-tap Ctrl is broken for real use.** Recording often starts and then stops about 0.1 s later. Use hold Left Win + Ctrl.
- **No installer, `.exe` or Start menu shortcut.** You start it with `run.ps1`.
- **Names and jargon get misheard.** There is no custom vocabulary yet.
- Clipboard restore keeps text only. An image or file on the clipboard is lost when you dictate.
- The hotkey can't be changed yet.
- Apps running as administrator won't receive the paste unless LocalFlow also runs as administrator.
- Windows shortcuts that start with Win + Ctrl (such as Win + Ctrl + D) also start a short recording. It is discarded if it's under 0.35 s.

## NPU roadmap

The larger models take over 7 seconds on the CPU for a 12-second clip, which is too slow for everyday dictation. The plan is to try running them through [OpenVINO](https://github.com/openvinotoolkit/openvino) on Intel NPUs and Arc GPUs. None of this is built, there is no date for it, and other NPU brands haven't been looked at.

The speech engine sits behind one small class in [`app/speech/transcriber.py`](app/speech/transcriber.py), which is where an NPU backend would go. If you have an NPU laptop and want to help, open an issue or a pull request.

## Code layout

```
main.py                       entry point, logging, single instance
app/controller.py             hotkey -> record -> transcribe -> paste
app/system/hotkeys.py         keyboard hook, push-to-talk, double-tap
app/system/text_insertion.py  clipboard + Ctrl+V, clipboard restore
app/system/windows.py         Win32 focus and key helpers
app/audio/recorder.py         microphone capture (16 kHz mono)
app/speech/transcriber.py     faster-whisper engine
app/ui/                       pill, settings window, tray icon, sounds
assets/make_icon.py           renders localflow.svg to .png and .ico
```

For automated tests only: `LOCALFLOW_ACCEPT_INJECTED=1` lets synthetic key events trigger the hotkey, and `LOCALFLOW_TEST_WAV=<file.wav>` replaces microphone audio.

## License

[MIT](LICENSE), © 2026 abhiraajr.

This repo contains only LocalFlow's own code. Its dependencies are installed separately by pip and keep their own licenses. Two of them, [PySide6](https://doc.qt.io/qtforpython-6/licenses.html) and [pynput](https://github.com/moses-palmer/pynput), are available under the LGPLv3. If you redistribute LocalFlow bundled with them, for example as an `.exe`, you also have to meet the LGPL's terms.
