"""LocalFlow entry point: local push-to-talk dictation for Windows."""
from __future__ import annotations

import ctypes
import logging
import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.core.settings_manager import config_dir

ROOT = Path(__file__).resolve().parent


def setup_logging() -> None:
    handlers: list[logging.Handler] = [logging.FileHandler(config_dir() / "localflow.log", encoding="utf-8")]
    if sys.stdout is not None:
        handlers.append(logging.StreamHandler(sys.stdout))
    logging.basicConfig(level=logging.INFO, handlers=handlers,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def single_instance() -> bool:
    ctypes.windll.kernel32.CreateMutexW(None, False, "LocalFlow.SingleInstance")
    return ctypes.windll.kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


def main() -> int:
    setup_logging()
    if not single_instance():
        logging.warning("LocalFlow is already running")
        return 0
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("LocalFlow")
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    icon = QIcon(str(ROOT / "assets" / "localflow.ico"))
    app.setWindowIcon(icon)

    from app.controller import Controller
    controller = Controller(app, icon)  # noqa: F841 (keep reference)
    logging.info("LocalFlow running. Hold Left Win + Ctrl to dictate.")
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
