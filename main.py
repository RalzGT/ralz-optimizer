import sys
from PySide6.QtWidgets import QApplication
from src.ui.main_window import MainWindow

if __name__ == "__main__":
    # Ensure Python's path includes the project root for imports
    sys.path.append(sys.path[0])

    app = QApplication(sys.argv)

    # Apply basic theme if needed
    window = MainWindow()
    window.show()

    sys.exit(app.exec())
