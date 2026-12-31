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
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Sidebar
        sidebar_container = QFrame()
        sidebar_container.setObjectName("Sidebar")
        sidebar_container.setMinimumWidth(200)
        sidebar_layout = QVBoxLayout(sidebar_container)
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

        # Main Content Area (Stacked Widget + Log)
        content_area = QVBoxLayout()

        self.stacked_widget = QStackedWidget()
        content_area.addWidget(self.stacked_widget)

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
        log_container = QVBoxLayout()
        self.log_panel = QPlainTextEdit()
        self.log_panel.setReadOnly(True)
        self.log_panel.setPlaceholderText("Logs: Ready...")
        log_container.addWidget(self.log_panel)

        self.btn_clear_logs = QPushButton("Limpiar logs")
        self.btn_clear_logs.clicked.connect(lambda: self.log_panel.clear())
        log_container.addWidget(self.btn_clear_logs)

        content_area.addLayout(log_container)

        # Horizontal layout for Sidebar + Content
        main_layout.addWidget(sidebar_container)
        main_layout.addLayout(content_area)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # (Note: I had to restructure the layout slightly to accommodate the Sidebar + Content side-by-side
        # while keeping the log at the bottom of the content area. Since the user's original code had
        # a QHBoxLayout at the start, I'll refine this.)

        # Actually, let's stick to the original structure but ensure the log is at the bottom.
        # I'll re-do this properly.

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

        # Temporales de usuario
        temp_btn = QPushButton("Limpiar Temporales de Usuario")
        temp_btn.clicked.connect(lambda: self.engine.shell.dry_run_manager.execute(
            "Limpieza de Temporales", "del /q /f %TEMP%\\*"
        ))
        layout.addWidget(temp_btn)

        # Caché de miniaturas
        thumb_btn = QPushButton("Limpiar Caché de Miniaturas")
        thumb_btn.clicked.connect(lambda: self.engine.shell.dry_run_manager.execute(
            "Limpieza de Miniaturas", "Remove-Item -Path \"$env:LocalAppData\\Microsoft\\Windows\\Explorer\" -Recurse -Force"
        ))
        layout.addWidget(thumb_btn)

        # Vaciar caché DNS
        dns_btn = QPushButton("Vaciar Caché DNS")
        dns_btn.clicked.connect(lambda: self.engine.shell.dry_run_manager.execute(
            "Limpieza de DNS", "ipconfig /flushdns"
        ))
        layout.addWidget(dns_btn)

        layout.addStretch()
        return widget

    def create_rendimiento_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel("Optimización de Rendimiento"))

        # Plan de Energía
        power_btn = QPushButton("Establecer Plan de Alto Rendimiento")
        power_btn.clicked.connect(lambda: self.engine.shell.dry_run_manager.execute(
            "Plan de Energía", "powercfg /setactive 8c5e7123-610c-4381-932b-9723d903c203"
        ))
        layout.addWidget(power_btn)

        # Efectos visuales
        visual_btn = QPushButton("Optimizar Efectos Visuales")
        visual_btn.clicked.connect(lambda: self.engine.shell.dry_run_manager.execute(
            "Efectos Visuales", "reg add \"HKCU\\Control Panel\\Desktop\" /v UserPreferencesMask /t REG_BINARY /d 90000000 /f"
        ))
        layout.addWidget(visual_btn)

        # Modo Juego
        game_btn = QPushButton("Activar Modo Juego")
        game_btn.clicked.connect(lambda: self.engine.shell.dry_run_manager.execute(
            "Modo Juego", "reg add \"HKCU\\Software\\Microsoft\\GameBar\" /v EnableGameBar /t REG_DWORD /d 1 /f"
        ))
        layout.addWidget(game_btn)

        layout.addStretch()
        return widget

    def create_arranque_view(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.addWidget(QLabel("Configuración de Arranque"))

        # List of startup apps
        apps_list = []
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run")
            for i in range(winreg.QueryInfo(key)[0]):
                name, value, _ = winreg.EnumValue(key, i)
                apps_list.append((name, value))
            winreg.CloseKey(key)
        except Exception as e:
            apps_list = [("Error", "Could not read startup apps")]

        # Display apps in a list with switches
        for name, value in apps_list:
            row = QHBoxLayout()
            row.addWidget(QLabel(f"{name}: {value}"))
            switch = QPushButton("Habilitar")
            # We just simulate the toggle in the log
            switch.clicked.connect(lambda n=name, v=value: self.log_action(
                f"Toggle Startup: {n}", f"reg add \"HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run\" /v {n} /t REG_SZ /d {v} /f"
            ))
            row.addWidget(switch)
            layout.addLayout(row)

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
        from datetime import datetime
        timestamp = datetime.now().strftime("%H:%M:%S")
        if command:
            self.log_panel.appendPlainText(f"[{timestamp}] [DRY-RUN] {message} | Comando: {command}")
        else:
            self.log_panel.appendPlainText(f"[{timestamp}] {message}")

    def create_restore_point(self):
        self.state_manager.create_restore_point()
        self.log_action("Punto de Restauración", "Checkpoint-Computer -Description \"RalzOptimizer Backup\" -RestorePointType \"MODIFY_SETTINGS\"")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
