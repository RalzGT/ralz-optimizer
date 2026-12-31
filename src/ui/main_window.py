"""
MainWindow for RalzOptimizer.
Handles the main layout, telemetry updates, and navigation between different views.
"""

from datetime import datetime
from typing import Any, Dict, List

from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QScrollArea,
    QPlainTextEdit,
    QFrame,
    QComboBox,
    QCheckBox,
)
from PySide6.QtCore import Qt, QThread, Signal, QTimer

from src.ui.widgets.cards import MetricCard, StatusCard, InteractiveCard
from src.utils.scanner import SystemScanner
from src.core.dry_run import DryRunManager
from src.core.optimizer import OptimizerEngine
from src.utils.telemetry import TelemetryProvider

class ScanWorker(QThread):
    """Worker thread to perform system scanning without freezing the UI."""
    finished = Signal(dict)

    def run(self):
        scanner = SystemScanner()
        results = scanner.scan_all()
        self.finished.emit(results)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RalzOptimizer - Modo Seguro")
        self.resize(1100, 800)

        # State
        self.scan_results = {}
        self.optimizer = None
        self.log_widget = None
        self.stack = None

        # UI Components
        self.metric_cards = {}  # Store references for telemetry update
        self.views = {}

        self.init_ui()
        self.setup_logic()
        self.setup_telemetry()

    def init_ui(self):
        """Initializes the main window layout and widgets."""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # --- Left Sidebar ---
        sidebar = QFrame()
        sidebar.setFixedWidth(220)
        sidebar.setObjectName("Sidebar")
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(10, 20, 10, 20)
        sidebar_layout.setSpacing(15)

        title_label = QLabel("RalzOptimizer")
        title_label.setStyleSheet("font-weight: bold; font-size: 20px; color: #ffffff;")
        subtitle_label = QLabel("v0.3 · Modo Seguro")
        subtitle_label.setStyleSheet("font-size: 10px; color: #aaaaaa;")

        sidebar_layout.addWidget(title_label)
        sidebar_layout.addWidget(subtitle_label)
        sidebar_layout.addSpacing(30)

        # Nav Buttons
        nav_buttons = [
            ("Dashboard", 0),
            ("Limpieza", 1),
            ("Rendimiento", 2),
            ("Arranque", 3),
        ]
        for text, index in nav_buttons:
            btn = QPushButton(text)
            btn.setMinimumHeight(40)
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, i=index: self.switch_view(i))
            sidebar_layout.addWidget(btn)

        sidebar_layout.addStretch()
        main_layout.addWidget(sidebar)

        # --- Right Content Area ---
        right_container = QVBoxLayout()
        main_layout.addLayout(right_container)

        # Header
        header_widget = QFrame()
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(20, 10, 20, 10)

        self.header_title = QLabel("Dashboard")
        self.header_title.setStyleSheet("font-weight: bold; font-size: 18px;")

        rescan_btn = QPushButton("Re-escanear")
        rescan_btn.setMinimumHeight(30)
        rescan_btn.clicked.connect(self.perform_scan)

        sim_pill = QLabel("Modo Simulación: ACTIVO")
        sim_pill.setStyleSheet(
            "padding: 5px 10px; border-radius: 10px; background-color: #3a2e14; color: #f5b942; font-size: 10px;"
        )

        header_layout.addWidget(self.header_title)
        header_layout.addStretch()
        header_layout.addWidget(rescan_btn)
        header_layout.addWidget(sim_pill)
        right_container.addWidget(header_widget)

        # Central Stacked Widget
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        self.stack = QStackedWidget()
        scroll_area.setWidget(self.stack)
        right_container.addWidget(scroll_area)

        # Log Panel
        log_container = QFrame()
        log_container.setFixedHeight(140)
        log_layout = QVBoxLayout(log_container)

        log_title_bar = QHBoxLayout()
        log_title_bar.addWidget(QLabel("Logs de Operaciones"))
        clear_btn = QPushButton("Limpiar")
        clear_btn.clicked.connect(lambda: self.log_widget.clear())
        log_title_bar.addWidget(clear_btn)

        log_layout.addLayout(log_title_bar)

        self.log_widget = QPlainTextEdit()
        self.log_widget.setReadOnly(True)
        log_layout.addWidget(self.log_widget)

        right_container.addWidget(log_container)

        # Create views
        self.views[0] = self.create_dashboard_view()
        self.views[1] = self.create_cleanup_view()
        self.views[2] = self.create_performance_view()
        self.views[3] = self.create_startup_view()

        for i, view in sorted(self.views.items()):
            self.stack.addWidget(view)

    def setup_logic(self):
        """Initialize the engine and dry run manager."""
        self.optimizer = OptimizerEngine(
            dry_run=True,
            log_callback=self.log_message
        )
        self.dry_run_manager = DryRunManager(
            enabled=True,
            log_callback=self.log_message
        )

    def setup_telemetry(self):
        """Setup timer for telemetry updates."""
        self.telemetry_timer = QTimer()
        self.telemetry_timer.timeout.connect(self.update_telemetry)
        self.telemetry_timer.start(1500)

    def log_message(self, action_type: str, message: str):
        """Logs an action with a timestamp and dry-run prefix."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        text = f"[{timestamp}] [DRY-RUN] {action_type} | {message}"
        self.log_widget.appendPlainText(text)

    def switch_view(self, index: int):
        self.stack.setCurrentIndex(index)
        self.header_title.setText(["Dashboard", "Limpieza Segura", "Rendimiento", "Arranque"][index])

    def update_telemetry(self):
        """Updates the metric cards with real-time data."""
        stats = TelemetryProvider.get_system_stats()
        if "cpu_usage" in stats:
            self.metric_cards["cpu"].update_value(stats["cpu_usage"], "CPU")
        if "ram_usage" in stats:
            self.metric_cards["ram"].update_value(stats["ram_usage"], "RAM")
        if "disk_usage" in stats:
            self.metric_cards["disco"].update_value(stats["disk_usage"], "Disco")

    def perform_scan(self):
        self.log_message("SCAN", "Iniciando escaneo del sistema...")
        self.worker = ScanWorker()
        self.worker.finished.connect(self.on_scan_finished)
        self.worker.start()

    def on_scan_finished(self, results: Dict[str, Any]):
        self.scan_results = results
        self.log_message("SCAN", "Escaneo finalizado exitosamente.")
        self.update_view_data()

    def update_view_data(self):
        """Updates all views with the scanned results."""
        # Dashboard Cards update handled via individual card references if needed,
        # but for this architecture, we update the widget content.
        pass

    def create_dashboard_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Metric Cards
        row1 = QHBoxLayout()
        self.metric_cards = {
            "cpu": MetricCard("CPU", 0.0, "Carga de procesador"),
            "ram": MetricCard("RAM", 0.0, "Memoria utilizada"),
            "disco": MetricCard("Disco", 0.0, "Espacio en disco principal")
        }
        for card in self.metric_cards.values():
            row1.addWidget(card)
        layout.addLayout(row1)

        # Status Cards Grid
        grid_layout = QHBoxLayout()
        status_data = [
            ("Temporales", "0 MB", "Limpio"),
            ("Plan de energía", "Equilibrado", "Activo"),
            ("Hibernación", "Desactivado", "Seguro"),
            ("Suspensión CA/CC", "300 min", "Configurado")
        ]

        grid_row1 = QHBoxLayout()
        grid_row2 = QHBoxLayout()

        for i, (title, val, status) in enumerate(status_data):
            card = StatusCard(title, val, status)
            if i < 2:
                grid_row1.addWidget(card)
            else:
                grid_row2.addWidget(card)

        grid_layout.addLayout(grid_row1)
        grid_layout.addLayout(grid_row2)
        layout.addLayout(grid_layout)

        btn_restore = QPushButton("Crear Punto de Restauración")
        btn_restore.setMinimumHeight(40)
        btn_restore.clicked.connect(lambda: self.log_message("SYSTEM", "Crear punto de restauración (Simulado)"))
        layout.addWidget(btn_restore)

        return widget

    def create_cleanup_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        data = [
            ("Archivos Temporales", "Limpiar %TEMP%", "Limpio"),
            ("Caché de Miniaturas", "Eliminar archivos de caché", "Limpio"),
            ("Caché DNS", "Flush DNS", "Limpio")
        ]

        for title, desc, status in data:
            card = InteractiveCard(title, desc, status, "button", "Simular",
                                   on_action=lambda: self.log_message("CLEANUP", f"Simulando limpieza de {title}"))
            layout.addWidget(card)

        return widget

    def create_performance_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # Plan de Energía
        plans = self.scan_results.get("power_and_sleep", {}).get("available_schemes", [])
        # If no results yet, provide fallback to avoid crash
        if not plans:
            plans = [{"name": "Balanced", "guid": "dummy"}]

        active_scheme = self.scan_results.get("power_and_sleep", {}).get("active_scheme")
        active_name = active_scheme.get("name") if active_scheme else "No detectado"

        card1 = InteractiveCard("Plan de Energía", "Selecciona el plan activo", "Activo", "combo",
                                 [p["name"] for p in plans], "Seleccionar")
        # Note: Logic for combo mapping would go here in a full impl, but for UI creation:
        # We'll just provide the widget for now.
        layout.addWidget(card1)

        # Hibernación
        hiber_status = self.scan_results.get("hibernation", {}).get("hibernation_status", "Desactivado")
        card2 = InteractiveCard("Hibernación", "Habilitar/Deshabilitar hiberfil.sys", "Estado", "switch",
                                  hiber_status == "Enabled", "Toggle")
        card2.clicked.connect(lambda: self.log_message("PERF", "Cambiar estado de Hibernación (Simulado)"))
        layout.addWidget(card2)

        # Suspensión CA
        ac_timeout = self.scan_results.get("power_and_sleep", {}).get("sleep_settings", {}).get("ac_timeout", "Desconocido")
        card3 = InteractiveCard("Suspensión CA", f"Tiempo de espera AC: {ac_timeout}", "Configurado", "combo",
                                 ["15 min", "30 min", "60 min", "Nunca"], "Seleccionar")
        layout.addWidget(card3)

        # Visuales
        transp = "Activado" if self.scan_results.get("visual_and_gaming", {}).get("enable_transparency") else "Desactivado"
        card4 = InteractiveCard("Transparencias", "Habilitar efectos de transparencia", transp, "switch", True, "Toggle")
        layout.addWidget(card4)

        anim = "Activado" if self.scan_results.get("visual_and_gaming", {}).get("min_animate") else "Desactivado"
        card5 = InteractiveCard("Animaciones", "Desactivar animaciones de ventana", anim, "switch", False, "Toggle")
        layout.addWidget(card5)

        mode_juego = "Activado" if self.scan_results.get("visual_and_gaming", {}).get("auto_game_mode_enabled") else "Desactivado"
        card6 = InteractiveCard("Modo Juego", "Habilitar Game Mode de Windows", mode_juego, "switch", True, "Toggle")
        layout.addWidget(card6)

        return widget

    def create_startup_view(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)

        apps = self.scan_results.get("startup_apps", [])
        if not apps:
            layout.addWidget(QLabel("No se detectaron aplicaciones de inicio."))
        else:
            for app in apps:
                card = InteractiveCard(
                    app.get("name", "Desconocido"),
                    f"Origen: {app.get('source', 'Desconocido')}",
                    "Habilitado" if app.get("enabled") else "Deshabilitado",
                    "switch",
                    app.get("enabled", True),
                    "Toggle"
                )
                card.clicked.connect(lambda a=app: self.log_message("STARTUP", f"Cambiar estado de {a.get('name')} (Simulado)"))
                layout.addWidget(card)

        return widget
