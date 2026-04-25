from __future__ import annotations

import asyncio
import sys

from PySide6.QtWidgets import QApplication
from qasync import QEventLoop

from sshton.config_store import ConfigStore
from sshton.ui.main_window import MainWindow


def run() -> int:
    if QApplication.instance() is not None:
        raise RuntimeError("QApplication already exists")

    qapp = QApplication(sys.argv)
    loop = QEventLoop(qapp)
    asyncio.set_event_loop(loop)
    config_store = ConfigStore()
    main_window = MainWindow(config_store=config_store)
    main_window.show()

    stop_event = asyncio.Event()
    qapp.aboutToQuit.connect(stop_event.set)

    with loop:
        loop.run_until_complete(stop_event.wait())

    return 0
