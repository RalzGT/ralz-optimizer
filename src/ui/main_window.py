import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QPushButton, QFrame, QProgressBar, QStackedWidget, QPlainTextEdit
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

        # Update telemetry every 1500ms
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_stats)
        self.timer.start(1500)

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

        self.btn_dashboard = QPushButton("Dashboard")
        self.btn_limpieza = QPushButton("Limpieza Segura")
        self.btn_rendimiento = QPushButton("Rendimiento")
        self.btn_arranque = QPushButton("Arranque")

        sidebar_layout.addWidget(self.btn_dashboard)
        sidebar_layout.addWidget(self.btn_limpieza)
        sidebar_layout.addWidget(self.btn_rendimiento)
        sidebar_layout.addWidget(self.btn_arranque)
        sidebar_layout.addStretch()
        main_layout.addWidget(sidebar)

        # Main Content Area (Stacked Widget + Log)
        content_container = QVBoxLayout()
        main_layout.addLayout(content_container)

        self.stacked_widget = QStackedWidget()
        content_container.addWidget(self.stacked_widget)

        # Define Views
        self.view_dashboard = self.create_dashboard_view()
        self.view_limpieza = self.create_limpieza_view()
        self.view_rendimiento = self.create_rendimiento_view()
        self.view_arranque = self.create_arranque_view()

        self.stacked_widget.addWidget(self.view_dashboard)
        self.stacked_widget.addWidget(self.view_limpieza)
        self.stacked_widget.addWidget(self.view_rendimiento)
        self.stacked_widget.addWidget(self.view_arranque)

        # Connections
        self.btn_dashboard.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(0))
        self.btn_limpieza.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(1))
        self.btn_rendimiento.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(2))
        self.btn_arranque.clicked.connect(lambda: self.stacked_widget.setCurrentIndex(3))

        # Log Panel (Persistent at the bottom)
        self.log_panel = QPlainTextEdit()
        self.log_panel.setReadOnly(True)
        self.log_panel.setPlaceholderText("Logs: Ready...")
        content_container.addWidget(self.log_panel)

    def create_dashboard_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        header = QHBoxLayout()
        header.addWidget(QLabel("Dashboard"))
        header.addStretch()
        header.addWidget(QLabel("Modo Simulación: ACTIVO", objectName="StatusBadge"))
        layout.addLayout(header)

        stats_layout = QHBoxLayout()
        self.cpu_card = self.create_card("CPU Usage", "0%")
        self.ram_card = self.create_card("RAM Usage", "0%")
        self.disk_card = self.create_card("Disk Usage", "0%")

        stats_layout.addWidget(self.cpu_card)
        stats_layout.addWidget(self.ram_card)
        stats_layout.addWidget(self.disk_card)
        layout.addLayout(stats_layout)

        actions_layout = QHBoxLayout()
        btn_restore = QPushButton("Crear Punto de Restauración")
        btn_restore.clicked.connect(self.create_restore_point)
        actions_layout.addWidget(btn_restore)
        actions_layout.addStretch()
        layout.addLayout(actions_layout)

        return widget

    def create_limpieza_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel("Limpieza Segura"))
        layout.addWidget(QPushButton("Iniciar Limpieza (Simulada)"))
        layout.addStretch()
        return widget

    def create_rendimiento_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel("Optimización de Rendimiento"))
        layout.addWidget(QPushButton("Aplicar Mejoras (Simuladas)"))
        layout.addStretch()
        return widget

    def create_arranque_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel("Configuración de Arranque"))
        layout.addWidget(QPushButton("Optimizar Inicio (Simulado)"))
        layout.addStretch()
        return widget

    def create_card(self, title, value):
        card = QFrame(objectName="Card")
        layout = QVBoxLayout(card)
        layout.addWidget(QLabel(title))
        self.val_label = QLabel(value)
        self.val_label.setStyleSheet("font-size: 24px; font-weight: bold;")
        layout.addWidget(self.val_label)
        return card

    def apply_styles(self):
        try:
            with open("src/ui/styles/style.qss", "r") as f:
                self.setStyleSheet(f.read())
        except FileNotFoundError:
            pass

    def update_stats(self):
        stats = TelemetryProvider.get_system_stats()
        self.cpu_card.findChildren(QLabel)[1].setText(f"{stats['cpu_usage']}%")
        self.ram_card.findChildren(QLabel)[1].setText(f"{stats['ram_usage']}%")
        self.disk_card.findChildren(QLabel)[1].setText(f"{stats['disk_usage']}%")

    def log_action(self, message, command=None):
        if command:
            self.log_panel.appendPlainText(f"[DRY-RUN] {message} | Command: {command}")
        else:
            self.log_panel.appendPlainText(message)

    def create_restore_point(self):
        self.state_manager.create_restore_point()
        self.log_action("System Restore Point Created.")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
