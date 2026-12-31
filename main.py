import ctypes
import multiprocessing
import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from src.ui.main_window import MainWindow
from src.utils.paths import get_resource_path


def set_windows_app_id() -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Ralz.RalzOptimizer.Suite.1.0")
    except Exception:
        pass


if __name__ == "__main__":
    multiprocessing.freeze_support()
    set_windows_app_id()

    app = QApplication(sys.argv)
    app.setApplicationName("RalzOptimizer")
    app.setApplicationVersion("1.0.0")

    icon_path = get_resource_path("assets/icon.ico")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    window = MainWindow()
    window.show()

    sys.exit(app.exec())