from datetime import datetime
import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QStackedWidget, QProgressBar, QFrame,
    QPlainTextEdit, QSizePolicy
)
from PySide6.QtCore import Qt, QTimer, Slot
from PySide6.QtGui import QFont

from src.core.optimizer import OptimizerEngine
from src.core.dry_run import DryRunManager
from src.utils.telemetry import TelemetryProvider

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RalzOptimizer")
        self.resize(1100, 800)

        # Initialize backend logic
        # Note: In a real app, these would be configured from a config file
        self.dry_run_manager = DryRunManager(enabled=True, log_callback=self.log_message)
        self.optimizer = OptimizerEngine(dry_run=True, log_callback=self.log_message)
        self.telemetry = TelemetryProvider()

        self.init_ui()

        # Update loop for dashboard
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_dashboard_stats)
        self.timer.start(1500)

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # --- Sidebar ---
        sidebar = QFrame()
        sidebar.setFixedWidth(220)
        sidebar.setObjectName("Sidebar")
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(10, 20, 10, 20)
        sidebar_layout.setSpacing(15)

        title_lbl = QLabel("RalzOptimizer")
        title_lbl.setStyleSheet("font-size: 20px; font-weight: bold; color: white;")
        title_lbl.setAlignment(Qt.AlignCenter)

        subtitle_lbl = QLabel("v0.2 · Seguro")
        subtitle_lbl.setStyleSheet("font-size: 12px; color: #a0a0a0;")
        subtitle_lbl.setAlignment(Qt.AlignCenter)

        sidebar_layout.addWidget(title_lbl)
        sidebar_layout.addWidget(subtitle_lbl)
        sidebar_layout.addSpacing(30)

        # Navigation Buttons
        self.btn_dashboard = QPushButton("Dashboard")
        self.btn_cleanup = QPushButton("Limpieza Segura")
        self.btn_performance = QPushButton("Rendimiento")
        self.btn_startup = QPushButton("Arranque")

        for btn in [self.btn_dashboard, self.btn_cleanup, self.btn_performance, self.btn_startup]:
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFixedHeight(45)
            sidebar_layout.addWidget(btn)

        sidebar_layout.addStretch()
        main_layout.addWidget(sidebar)

        # --- Main Area ---
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # Header area
        header = QFrame()
        header.setFixedHeight(60)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 0, 20, 0)

        self.section_title = QLabel("Dashboard")
        self.section_title.setStyleSheet("font-size: 24px; font-weight: bold;")

        status_pill = QLabel("Modo Simulación: ACTIVO")
        status_pill.setStyleSheet("""
            background-color: #d32f2f;
            color: white;
            padding: 4px 12px;
            border-radius: 15px;
            font-weight: bold;
            font-size: 12px;
        """)
        status_pill.setFixedWidth(180)
        status_pill.setAlignment(Qt.AlignCenter)

        header_layout.addWidget(self.section_title)
        header_layout.addStretch()
        header_layout.addWidget(status_pill)

        content_layout.addWidget(header)

        # Stacked Widget for Views
        self.stacked_widget = QStackedWidget()
        content_layout.addWidget(self.stacked_widget)

        # Create Views
        self.view_dashboard = self.create_dashboard_view()
        self.view_cleanup = self.create_cleanup_view()
        self.view_performance = self.create_performance_view()
        self.view_startup = self.create_startup_view()

        self.stacked_widget.addWidget(self.view_dashboard)
        self.stacked_widget.addWidget(self.view_cleanup)
        self.stacked_widget.addWidget(self.view_performance)
        self.stacked_widget.addWidget(self.view_startup)

        # --- Log Panel ---
        log_container = QWidget()
        log_layout = QVBoxLayout(log_container)
        log_layout.setContentsMargins(10, 0, 10, 10)

        self.log_display = QPlainTextEdit()
        self.log_display.setReadOnly(True)
        self.log_display.setPlaceholderText("Logs de actividad...")
        self.log_display.setStyleSheet("background-color: #1e1e1e; color: #dcdcdc; font-family: 'Consolas';")

        btn_clear_logs = QPushButton("Limpiar Logs")
        btn_clear_logs.setFixedWidth(100)
        btn_clear_logs.clicked.connect(lambda: self.log_display.clear())

        log_layout.addWidget(self.log_display)
        log_layout.addWidget(btn_clear_logs)

        content_layout.addWidget(log_container)
        main_layout.addWidget(content_widget)

        # Button connections
        self.btn_dashboard.clicked.connect(lambda: self.switch_view(0))
        self.btn_cleanup.clicked.connect(lambda: self.switch_view(1))
        self.btn_performance.clicked.connect(lambda: self.switch_view(2))
        self.btn_startup.clicked.connect(lambda: self.switch_view(3))

        # Highlight active button
        self.btn_dashboard.setProperty("active", True)
        self.update_button_styles()

    def create_dashboard_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setContentsMargins(30, 30, 30, 30)
        layout.setSpacing(20)

        # Cards Container
        cards_layout = QHBoxLayout()

        # Card 1: CPU
        card_cpu = QFrame()
        card_cpu.setObjectName("Card")
        card_cpu_layout = QVBoxLayout(card_cpu)
        card_cpu_layout.addWidget(QLabel("Uso de CPU"))
        self.cpu_val_lbl = QLabel("0%")
        self.cpu_val_lbl.setStyleSheet("font-size: 32px; font-weight: bold;")
        card_cpu_layout.addWidget(self.cpu_val_lbl)
        self.cpu_bar = QProgressBar()
        card_cpu_layout.addWidget(self.cpu_bar)
        cards_layout.addWidget(card_cpu)

        # Card 2: RAM
        card_ram = QFrame()
        card_ram.setObjectName("Card")
        card_ram_layout = QVBoxLayout(card_ram)
        card_ram_layout.addWidget(QLabel("Memoria RAM"))
        self.ram_val_lbl = QLabel("0%")
        self.ram_val_lbl.setStyleSheet("font-size: 32px; font-weight: bold;")
        card_ram_layout.addWidget(self.ram_val_lbl)
        self.ram_bar = QProgressBar()
        card_ram_layout.addWidget(self.ram_bar)
        cards_layout.addWidget(card_ram)

        # Card 3: Disk
        card_disk = QFrame()
        card_disk.setObjectName("Card")
        card_disk_layout = QVBoxLayout(card_disk)
        card_disk_layout.addWidget(QLabel("Disco (C:)"))
        self.disk_val_lbl = QLabel("0%")
        self.disk_val_lbl.setStyleSheet("font-size: 32px; font-weight: bold;")
        card_disk_layout.addWidget(self.disk_val_lbl)
        self.disk_bar = QProgressBar()
        card_disk_layout.addWidget(self.disk_bar)
        cards_layout.addWidget(card_disk)

        layout.addLayout(cards_layout)

        btn_restore = QPushButton("Crear Punto de Restauración")
        btn_restore.setMinimumHeight(50)
        btn_restore.setStyleSheet("background-color: #0078D4; color: white; font-weight: bold; border-radius: 8px;")
        btn_restore.clicked.connect(self.create_restore_point)
        layout.addWidget(btn_restore)

        return widget

    def create_cleanup_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel("Limpieza Segura de Archivos Temporales"))
        btn_exec = QPushButton("Ejecutar Limpieza Segura")
        btn_exec.clicked.connect(lambda: self.run_action("Limpieza", "run_safe_cleanup"))
        layout.addWidget(btn_exec)
        return widget

    def create_performance_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel("Optimización de Rendimiento (Planes de Energía)"))
        btn_exec = QPushButton("Aplicar Planes de Energía")
        btn_exec.clicked.connect(lambda: self.run_action("Rendimiento", "powercfg /hibernate off"))
        layout.addWidget(btn_exec)
        return widget

    def create_startup_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel("Gestión de Arranque (Registro HKCU)"))
        btn_exec = QPushButton("Optimizar Inicio")
        btn_exec.clicked.connect(lambda: self.run_action("Arranque", "winreg_startup_cleanup"))
        layout.addWidget(btn_exec)
        return widget

    def update_dashboard_stats(self):
        stats = self.telemetry.get_system_stats()
        self.cpu_val_lbl.setText(f"{stats['cpu_usage']}%")
        self.cpu_bar.setValue(int(stats['cpu_usage']))

        self.ram_val_lbl.setText(f"{stats['ram_usage']}%")
        self.ram_bar.setValue(int(stats['ram_usage']))

        self.disk_val_lbl.setText(f"{stats['disk_usage']}%")
        self.disk_bar.setValue(int(stats['disk_usage']))

    def run_action(self, action_name, command_key):
        # For this MVP, we use the optimizer engine
        # In a real app, we'd map command_key to specific methods
        if action_name == "Limpieza":
            self.optimizer.run_cleanup()
        elif action_name == "Rendimiento":
            self.optimizer.run_performance_tuning()
        elif action_name == "Arranque":
            self.optimizer.run_startup_management()

        self.log_message(action_name, command_key)

    def log_message(self, action_type, command):
        timestamp = datetime.now().strftime("%H:%M:%S")
        msg = f"[{timestamp}] [DRY-RUN] {action_type} | Comando: {command}"
        self.log_display.appendPlainText(msg)

    def create_restore_point(self):
        self.log_message("Sistema", "Crear Punto de Restauración")

    def switch_view(self, index):
        self.stacked_widget.setCurrentIndex(index)
        self.btn_dashboard.setProperty("active", index == 0)
        self.btn_cleanup.setProperty("active", index == 1)
        self.btn_performance.setProperty("active", index == 2)
        self.btn_startup.setProperty("active", index == 3)
        self.update_button_styles()

        titles = ["Dashboard", "Limpieza Segura", "Rendimiento", "Arranque"]
        self.section_title.setText(titles[index])

    def update_button_styles(self):
        for btn in [self.btn_dashboard, self.btn_cleanup, self.btn_performance, self.btn_startup]:
            if btn.property("active"):
                btn.setStyleSheet("background-color: #0078D4; color: white; border-radius: 8px;")
            else:
                btn.setStyleSheet("background-color: transparent; color: white; border-radius: 8px;")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
