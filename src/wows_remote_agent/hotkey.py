from __future__ import annotations

import threading
import time

from .controller import Controller
from .windows import emergency_hotkey_pressed


class EmergencyStopMonitor:
    def __init__(self, controller: Controller) -> None:
        self.controller = controller
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="emergency-stop", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)

    def _run(self) -> None:
        was_pressed = False
        while not self._stop.wait(0.1):
            pressed = emergency_hotkey_pressed()
            if pressed and not was_pressed:
                self.controller.abort(source="local_hotkey")
            was_pressed = pressed
            time.sleep(0.02)
