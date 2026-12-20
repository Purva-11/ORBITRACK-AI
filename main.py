"""ORBITRACK AI — Virtual FSOC Pointing, Acquisition and Tracking Laboratory entrypoint."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure ORBITRACK_AI root is on sys.path for both source execution and PyInstaller bundles
APP_ROOT = Path(__file__).resolve().parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from PySide6.QtWidgets import QApplication

from ui.main_window import OrbitrackMainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("ORBITRACK AI")
    app.setOrganizationName("ORBITRACK AI Research Lab")
    window = OrbitrackMainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
