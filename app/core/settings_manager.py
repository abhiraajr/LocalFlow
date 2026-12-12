"""Settings persisted as JSON in %APPDATA%\\LocalFlow\\settings.json."""
from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

log = logging.getLogger(__name__)


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    d = Path(base) / "LocalFlow"
    d.mkdir(parents=True, exist_ok=True)
    return d


@dataclass
class Settings:
    hotkey: str = "Hold Left Win + Ctrl, or double-tap Ctrl"
    microphone: int | None = None  # sounddevice device index; None = system default
    model: str = "small.en"
    language: str = "en"
    launch_at_startup: bool = False
    sound_feedback: bool = True
    restore_clipboard: bool = True
    extra: dict = field(default_factory=dict)


class SettingsManager:
    def __init__(self) -> None:
        self.path = config_dir() / "settings.json"
        self.settings = self._load()

    def _load(self) -> Settings:
        if not self.path.exists():
            return Settings()
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            known = {k: v for k, v in data.items() if k in Settings.__dataclass_fields__}
            return Settings(**known)
        except Exception:
            log.exception("Could not read settings; using defaults")
            return Settings()

    def save(self) -> None:
        self.path.write_text(json.dumps(asdict(self.settings), indent=2), encoding="utf-8")
        log.info("Settings saved to %s", self.path)
