import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QPushButton, QFrame, QProgressBar
)
from PySide6.QtCore import Qt, QTimer
from src.core.optimizer import OptimizerEngine
from src.utils.telemetry import TelemetryProvider
from src.core.state import StateManager

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RalzOptimizer")
        self.resize(1000, 700)

        self.engine = OptimizerEngine(dry_run=True)
        self.state_manager = StateManager()

        self.setup_ui()
        self.apply_styles()

        # Update telemetry every second
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_stats)
        self.timer.start(1000)

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setMinimumWidth(200)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.addWidget(QLabel("RalzOptimizer"))
        sidebar_layout.addSpacing(20)
        sidebar_layout.addWidget(QPushButton("Dashboard"))
        sidebar_layout.addWidget(QPushButton("Limpieza Segura"))
        sidebar_layout.addWidget(QPushButton("Rendimiento"))
        sidebar_layout.addWidget(QPushButton("Arranque"))
        sidebar_layout.addStretch()
        main_layout.addWidget(sidebar)

        # Main Content Area
        content_area = QVBoxLayout()
        main_layout.addLayout(content_area)

        # Header
        header = QHBoxLayout()
        header.addWidget(QLabel("Dashboard"))
        header.addStretch()
        header.addWidget(QLabel("Modo Simulación: ACTIVO", objectName="StatusBadge"))
        content_area.addLayout(header)

        # Stats Cards
        stats_layout = QHBoxLayout()

        self.cpu_card = self.create_card("CPU Usage", "0%")
        self.ram_card = self.create_card("RAM Usage", "0%")
        self.disk_card = self.create_card("Disk Usage", "0%")

        stats_layout.addWidget(self.cpu_card)
        stats_layout.addWidget(self.ram_card)
        stats_layout.addWidget(self.disk_card)
        content_area.addLayout(stats_layout)

        # Actions
        actions_layout = QHBoxLayout()
        btn_restore = QPushButton("Crear Punto de Restauración")
        btn_restore.clicked.connect(self.create_restore_point)
        actions_layout.addWidget(btn_restore)

        actions_layout.addStretch()
        content_area.addLayout(actions_layout)

        # Log Panel
        self.log_panel = QLabel("Logs: Ready...")
        self.log_panel.setWordWrap(True)
        content_area.addWidget(self.log_panel)

    def create_card(self, title, value):
        card = QFrame(objectName="Card")
        layout = QVBoxLayout(card)
        layout.addWidget(QLabel(title))
        self.val_label = QLabel(value)
        self.val_label.setStyleSheet("font-size: 24px; font-weight: bold;")
        layout.addWidget(self.val_label)
        return card

    def apply_styles(self):
        with open("src/ui/styles/style.qss", "r") as f:
            self.setStyleSheet(f.read())

    def update_stats(self):
        stats = TelemetryProvider.get_system_stats()
        self.cpu_card.findChildren(QLabel)[1].setText(f"{stats['cpu_usage']}%")
        self.ram_card.findChildren(QLabel)[1].setText(f"{stats['ram_usage']}%")
        self.disk_card.findChildren(QLabel)[1].setText(f"{stats['disk_usage']}%")

    def create_restore_point(self):
        self.state_manager.create_restore_point()
        self.log_panel.setText("Log: System Restore Point Created.")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
