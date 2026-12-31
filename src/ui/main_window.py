import ctypes
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import psutil
from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.optimizer import OptimizerEngine
from src.core.state import build_startup_approved_cmd
from src.ui.widgets.cards import InteractiveCard, MetricCard, StatusCard, TopProcessesCard
from src.utils.scanner import SystemScanner
from src.utils.telemetry import TelemetryProvider


def enable_windows_dark_titlebar(hwnd: int) -> None:
    """Enables Windows 11/10 native dark title bar via DWM API."""
    try:
        dwmapi = ctypes.windll.dwmapi
        val = ctypes.c_int(1)
        res = dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(hwnd),
            ctypes.c_int(20),
            ctypes.byref(val),
            ctypes.sizeof(val),
        )
        if res != 0:
            dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(hwnd),
                ctypes.c_int(19),
                ctypes.byref(val),
                ctypes.sizeof(val),
            )
    except Exception:
        pass


class ScanWorker(QThread):
    """Runs SystemScanner in background so the UI stays fluid."""

    finished = Signal(dict)

    def run(self) -> None:
        scanner = SystemScanner()
        results = scanner.scan_all()
        self.finished.emit(results)


class MainWindow(QMainWindow):
    SECTION_META = [
        ("Dashboard", "Telemetría en vivo, procesos activos, diagnóstico real y respaldos en 1 clic"),
        ("Limpieza Segura", "Limpieza controlada de archivos temporales, papelera, miniaturas y caché DNS"),
        ("Rendimiento", "Gestión de planes de energía, tiempos de suspensión, hibernación y efectos visuales"),
        ("Arranque", "Control reversible de aplicaciones en Registro (HKCU/HKLM) y Carpeta de Inicio"),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("RalzOptimizer v0.4 · Modo Seguro")
        self.resize(1160, 800)
        self.setMinimumSize(980, 670)

        self.scan_results: Dict[str, Any] = {}
        self.worker: Optional[ScanWorker] = None
        self.log_count = 0

        self.metric_cards: Dict[str, MetricCard] = {}
        self.status_cards: Dict[str, StatusCard] = {}
        self.top_proc_card: Optional[TopProcessesCard] = None
        self.snapshot_card: Optional[InteractiveCard] = None
        self.page_layouts: Dict[int, QVBoxLayout] = {}
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)

        self.setup_logic()
        self.apply_stylesheet()
        self.init_ui()
        self.setup_telemetry()

        QTimer.singleShot(120, self.perform_scan)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        enable_windows_dark_titlebar(int(self.winId()))

    def apply_stylesheet(self) -> None:
        qss_path = Path(__file__).resolve().parent / "styles" / "style.qss"
        if qss_path.exists():
            self.setStyleSheet(qss_path.read_text(encoding="utf-8"))

    def setup_logic(self) -> None:
        self.optimizer = OptimizerEngine(dry_run=True, log_callback=self.log_message)

    def init_ui(self) -> None:
        central = QWidget()
        central.setObjectName("CentralRoot")
        self.setCentralWidget(central)

        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 1. Fixed Left Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(234)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(16, 22, 16, 18)
        sb_layout.setSpacing(6)

        brand_title = QLabel("RalzOptimizer")
        brand_title.setObjectName("BrandTitle")
        brand_ver = QLabel("v0.4  ·  Whitelist & Snapshots")
        brand_ver.setObjectName("BrandVersion")

        sb_layout.addWidget(brand_title)
        sb_layout.addWidget(brand_ver)
        sb_layout.addSpacing(18)

        nav_lbl = QLabel("MÓDULOS")
        nav_lbl.setObjectName("NavSectionLabel")
        sb_layout.addWidget(nav_lbl)
        sb_layout.addSpacing(4)

        nav_items = [
            "◈   Dashboard",
            "✧   Limpieza Segura",
            "⚡  Rendimiento",
            "▸   Arranque",
        ]
        for idx, text in enumerate(nav_items):
            btn = QPushButton(text)
            btn.setObjectName("NavBtn")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            if idx == 0:
                btn.setChecked(True)
            btn.clicked.connect(lambda _checked=False, i=idx: self.switch_view(i))
            self.nav_group.addButton(btn, idx)
            sb_layout.addWidget(btn)

        sb_layout.addStretch(1)

        is_adm = self.optimizer.is_admin()
        safety_box = QFrame()
        safety_box.setObjectName("SafetyBox")
        sb_box_layout = QVBoxLayout(safety_box)
        sb_box_layout.setContentsMargins(12, 10, 12, 10)
        sb_box_layout.setSpacing(4)

        self.safety_title_lbl = QLabel("Protección Dry-Run Activa")
        self.safety_title_lbl.setObjectName("SafetyTitle")

        priv_txt = "Administrador" if is_adm else "Usuario estándar"
        self.safety_desc_lbl = QLabel(
            f"Permisos: {priv_txt}\nLista blanca verificada. Ningún cambio toca tu sistema en modo simulación."
        )
        self.safety_desc_lbl.setObjectName("SafetyText")
        self.safety_desc_lbl.setWordWrap(True)

        sb_box_layout.addWidget(self.safety_title_lbl)
        sb_box_layout.addWidget(self.safety_desc_lbl)
        sb_layout.addWidget(safety_box)

        # 2. Right Content Area
        right_container = QWidget()
        right_layout = QVBoxLayout(right_container)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        # Top Header
        header = QFrame()
        header.setObjectName("TopHeader")
        header.setFixedHeight(72)
        h_layout = QHBoxLayout(header)
        h_layout.setContentsMargins(24, 12, 24, 12)

        title_stack = QVBoxLayout()
        title_stack.setSpacing(2)
        self.header_title = QLabel(self.SECTION_META[0][0])
        self.header_title.setObjectName("HeaderTitle")
        self.header_subtitle = QLabel(self.SECTION_META[0][1])
        self.header_subtitle.setObjectName("HeaderSubtitle")
        title_stack.addWidget(self.header_title)
        title_stack.addWidget(self.header_subtitle)

        self.uptime_lbl = QLabel("Activo: --")
        self.uptime_lbl.setObjectName("UptimeBadge")
        self.uptime_lbl.setFixedHeight(28)

        self.rescan_btn = QPushButton("↻  Re-escanear")
        self.rescan_btn.setObjectName("SecondaryBtn")
        self.rescan_btn.setFixedHeight(30)
        self.rescan_btn.setCursor(Qt.PointingHandCursor)
        self.rescan_btn.clicked.connect(self.perform_scan)

        self.mode_btn = QPushButton("●  Modo Simulación: ACTIVO")
        self.mode_btn.setObjectName("SimBadge")
        self.mode_btn.setFixedHeight(30)
        self.mode_btn.setCursor(Qt.PointingHandCursor)
        self.mode_btn.setToolTip("Haz clic para alternar entre Modo Simulación (Dry-Run) y Ejecución Real protegida")
        self.mode_btn.clicked.connect(self.toggle_execution_mode)

        h_layout.addLayout(title_stack)
        h_layout.addStretch()
        h_layout.addWidget(self.uptime_lbl)
        h_layout.addSpacing(8)
        h_layout.addWidget(self.rescan_btn)
        h_layout.addSpacing(8)
        h_layout.addWidget(self.mode_btn)

        # Stacked Views
        self.stack = QStackedWidget()
        for idx in range(4):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

            page = QWidget()
            page.setObjectName("ScrollPage")
            p_layout = QVBoxLayout(page)
            p_layout.setContentsMargins(24, 16, 24, 18)
            p_layout.setSpacing(10)

            self.page_layouts[idx] = p_layout
            scroll.setWidget(page)
            self.stack.addWidget(scroll)

        self._build_dashboard_page()
        self._populate_cleanup_page()
        self._populate_performance_page()
        self._populate_startup_page()

        # Bottom Log Panel
        log_panel = QFrame()
        log_panel.setObjectName("LogPanel")
        log_layout = QVBoxLayout(log_panel)
        log_layout.setContentsMargins(24, 10, 24, 14)
        log_layout.setSpacing(6)

        log_header = QHBoxLayout()
        log_title = QLabel("Registro de Actividad · Auditoría de Comandos")
        log_title.setObjectName("LogTitle")
        self.log_counter_lbl = QLabel("0 eventos")
        self.log_counter_lbl.setObjectName("LogCounter")

        export_btn = QPushButton("Exportar .log")
        export_btn.setObjectName("GhostBtn")
        export_btn.setFixedSize(96, 26)
        export_btn.setCursor(Qt.PointingHandCursor)
        export_btn.clicked.connect(self.export_logs)

        clear_btn = QPushButton("Limpiar")
        clear_btn.setObjectName("GhostBtn")
        clear_btn.setFixedSize(78, 26)
        clear_btn.setCursor(Qt.PointingHandCursor)
        clear_btn.clicked.connect(self.clear_logs)

        log_header.addWidget(log_title)
        log_header.addSpacing(8)
        log_header.addWidget(self.log_counter_lbl)
        log_header.addStretch()
        log_header.addWidget(export_btn)
        log_header.addSpacing(6)
        log_header.addWidget(clear_btn)

        self.log_widget = QPlainTextEdit()
        self.log_widget.setObjectName("LogConsole")
        self.log_widget.setReadOnly(True)
        self.log_widget.setFixedHeight(120)
        self.log_widget.setPlaceholderText(
            "Los diagnósticos y comandos validados contra la lista blanca aparecerán aquí..."
        )

        log_layout.addLayout(log_header)
        log_layout.addWidget(self.log_widget)

        right_layout.addWidget(header)
        right_layout.addWidget(self.stack, 1)
        right_layout.addWidget(log_panel, 0)

        root_layout.addWidget(sidebar)
        root_layout.addWidget(right_container, 1)

    def toggle_execution_mode(self) -> None:
        is_adm = self.optimizer.is_admin()
        priv_txt = "Administrador" if is_adm else "Usuario estándar"

        if self.optimizer.dry_run:
            box = QMessageBox(self)
            box.setWindowTitle("Cambiar a Modo Ejecución Real")
            box.setIcon(QMessageBox.Warning)
            box.setText(
                "¿Deseas activar el Modo Ejecución Real?\n\n"
                f"• Nivel actual de permisos: {priv_txt}\n"
                "• Solo se permiten comandos aprobados en la lista blanca.\n"
                "• Tu snapshot de configuración está resguardado en backups/ para revertir cambios.\n"
                "• Acciones globales (como Hibernación o Punto de Restauración) requieren ejecutar la app como Administrador."
            )
            btn_stay = box.addButton("Mantener Simulación", QMessageBox.RejectRole)
            btn_live = box.addButton("Activar Ejecución Real", QMessageBox.AcceptRole)
            box.setDefaultButton(btn_stay)
            enable_windows_dark_titlebar(int(box.winId()))
            box.exec()

            if box.clickedButton() != btn_live:
                return

            if self.scan_results:
                self.optimizer.state.ensure_initial_snapshot(self.scan_results)

            self.optimizer.set_dry_run(False)
            self.mode_btn.setText("●  Ejecución Real: ACTIVA")
            self.mode_btn.setObjectName("LiveBadge")
            self.safety_title_lbl.setText("Modo Ejecución Real")
            self.safety_desc_lbl.setText(
                f"Permisos: {priv_txt}\nLos controles aplicarán cambios reales validados por lista blanca."
            )
            self.log_message("SEGURIDAD", f"Modo Ejecución Real habilitado por el usuario (Permisos: {priv_txt})", "MODO")
        else:
            self.optimizer.set_dry_run(True)
            self.mode_btn.setText("●  Modo Simulación: ACTIVO")
            self.mode_btn.setObjectName("SimBadge")
            self.safety_title_lbl.setText("Protección Dry-Run Activa")
            self.safety_desc_lbl.setText(
                f"Permisos: {priv_txt}\nLista blanca verificada. Ningún cambio toca tu sistema en modo simulación."
            )
            self.log_message("SEGURIDAD", "Modo Simulación (Dry-Run) reactivado. Sistema protegido.", "MODO")

        self.mode_btn.style().unpolish(self.mode_btn)
        self.mode_btn.style().polish(self.mode_btn)
        self._populate_cleanup_page()

    def setup_telemetry(self) -> None:
        psutil.cpu_percent(interval=None)
        self.telemetry_timer = QTimer(self)
        self.telemetry_timer.timeout.connect(self.update_telemetry)
        self.telemetry_timer.start(1500)
        QTimer.singleShot(200, self.update_telemetry)

    def update_telemetry(self) -> None:
        try:
            stats = TelemetryProvider.get_system_stats()
            self.uptime_lbl.setText(f"⏱  Activo: {stats['uptime']}")
            self.metric_cards["cpu"].update_value(
                stats["cpu_usage"],
                f"{stats['cpu_cores']} hilos lógicos activos",
            )
            self.metric_cards["ram"].update_value(
                stats["ram_usage"],
                f"{stats['ram_used_gb']:.1f} / {stats['ram_total_gb']:.1f} GB en uso",
            )
            self.metric_cards["disco"].update_value(
                stats["disk_usage"],
                f"{stats['disk_used_gb']:.0f} / {stats['disk_total_gb']:.0f} GB ocupados en {stats['drive_letter']}",
            )
        except Exception:
            pass

    def switch_view(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        title, subtitle = self.SECTION_META[index]
        self.header_title.setText(title)
        self.header_subtitle.setText(subtitle)

    def clear_logs(self) -> None:
        self.log_widget.clear()
        self.log_count = 0
        self.log_counter_lbl.setText("0 eventos")

    def export_logs(self) -> None:
        content = self.log_widget.toPlainText().strip()
        if not content:
            self.log_message("LOGS", "No hay eventos para exportar todavía.", "INFO")
            return
        log_dir = Path(__file__).resolve().parents[2] / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        fname = f"sesion_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        out_path = log_dir / fname
        out_path.write_text(content + "\n", encoding="utf-8")
        self.log_message("LOGS", f"Registro exportado en logs/{fname}", "INFO")

    def log_message(self, action_type: str, message: str, prefix: str = "DRY-RUN") -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] [{prefix}] {action_type} | {message}"
        self.log_widget.appendPlainText(line)
        sb = self.log_widget.verticalScrollBar()
        sb.setValue(sb.maximum())
        self.log_count += 1
        self.log_counter_lbl.setText(f"{self.log_count} evento" + ("" if self.log_count == 1 else "s"))

    def run_action(
        self,
        category: str,
        description: str,
        command: str,
        requires_admin: bool = False,
    ) -> bool:
        res = self.optimizer.execute_action(
            category=category,
            description=description,
            command=command,
            requires_admin=requires_admin,
        )
        return bool(res.get("ok"))

    def perform_scan(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        self.rescan_btn.setEnabled(False)
        self.rescan_btn.setText("Escaneando...")
        self.log_message("SCAN", "Escaneando diagnóstico del sistema en modo solo lectura...", prefix="INFO")

        self.worker = ScanWorker()
        self.worker.finished.connect(self.on_scan_finished)
        self.worker.start()

    def on_scan_finished(self, results: Dict[str, Any]) -> None:
        self.scan_results = results or {}
        self.rescan_btn.setEnabled(True)
        self.rescan_btn.setText("↻  Re-escanear")

        snap = self.optimizer.state.ensure_initial_snapshot(self.scan_results)
        active_snap = self.optimizer.state.load_active_snapshot() or snap
        if self.snapshot_card is not None and active_snap:
            lbl = active_snap.get("label", "Snapshot")
            tm = active_snap.get("saved_time_short", "--:--")
            self.snapshot_card.set_badge(f"{lbl} · {tm}", "good")

        self.update_view_data()

        tf = self.scan_results.get("temp_files", {})
        rb = self.scan_results.get("recycle_bin", {})
        total_mb = (
            float(tf.get("temp_mb", 0.0))
            + float(tf.get("thumbcache_mb", 0.0))
            + float(rb.get("recycle_mb", 0.0))
        )
        scheme = (self.scan_results.get("power_and_sleep", {}).get("active_scheme") or {}).get("name", "No detectado")
        apps_n = len(self.scan_results.get("startup_apps", []))
        self.log_message(
            "SCAN",
            f"Listo: {total_mb:.1f} MB limpiables (incl. papelera) · Plan: {scheme} · {apps_n} entrada(s) en arranque",
            prefix="INFO",
        )

    @staticmethod
    def _section_heading(text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setObjectName("SectionHeading")
        return lbl

    def _clear_layout(self, layout) -> None:
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
            elif item.layout() is not None:
                self._clear_layout(item.layout())

    def _handle_save_snapshot(self) -> None:
        if not self.scan_results:
            self.log_message("SNAPSHOT", "Espera a que termine el escaneo inicial.", "INFO")
            return
        snap = self.optimizer.state.save_manual_snapshot(self.scan_results)
        tm = snap.get("saved_time_short", "--:--")
        if self.snapshot_card is not None:
            self.snapshot_card.set_badge(f"Guardado · {tm}", "info")
        self.log_message("SNAPSHOT", "Configuración actual guardada en backups/saved_state.json", "INFO")

    def _handle_revert_snapshot(self) -> None:
        snap = self.optimizer.state.load_active_snapshot()
        if not snap:
            self.log_message("SNAPSHOT", "No existe snapshot previo para restaurar.", "ERROR")
            return
        count = self.optimizer.revert_to_saved_state(current_scan=self.scan_results)
        mode_word = "simulados" if self.optimizer.dry_run else "aplicados"
        if self.snapshot_card is not None:
            self.snapshot_card.set_badge(f"Revertido ({count} ajustes {mode_word})", "sim")

    def _build_dashboard_page(self) -> None:
        layout = self.page_layouts[0]
        self._clear_layout(layout)

        layout.addWidget(self._section_heading("TELEMETRÍA EN TIEMPO REAL"))

        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(12)
        self.metric_cards = {
            "cpu": MetricCard("Uso de CPU", 0.0, "Calculando carga..."),
            "ram": MetricCard("Memoria RAM", 0.0, "Calculando memoria..."),
            "disco": MetricCard("Disco del Sistema", 0.0, "Calculando espacio..."),
        }
        for card in self.metric_cards.values():
            metrics_row.addWidget(card)
        layout.addLayout(metrics_row)

        layout.addWidget(self._section_heading("DIAGNÓSTICO DETECTADO EN EL EQUIPO"))

        grid = QGridLayout()
        grid.setSpacing(12)
        self.status_cards = {
            "temp": StatusCard("Basura Temporal y Papelera", "Escaneando...", "Analizando %TEMP% y Papelera", "neutral"),
            "power": StatusCard("Plan de Energía Activo", "Escaneando...", "Consultando powercfg", "neutral"),
            "hiber": StatusCard("Hibernación del Sistema", "Escaneando...", "Consultando estado", "neutral"),
            "sleep": StatusCard("Suspensión (CA / Batería)", "Escaneando...", "Consultando tiempos", "neutral"),
        }
        grid.addWidget(self.status_cards["temp"], 0, 0)
        grid.addWidget(self.status_cards["power"], 0, 1)
        grid.addWidget(self.status_cards["hiber"], 1, 0)
        grid.addWidget(self.status_cards["sleep"], 1, 1)
        layout.addLayout(grid)

        layout.addWidget(self._section_heading("USO DE MEMORIA POR APLICACIÓN"))
        self.top_proc_card = TopProcessesCard()
        layout.addWidget(self.top_proc_card)

        layout.addWidget(self._section_heading("RESPALDO Y RECUPERACIÓN EN 1 CLIC"))

        self.snapshot_card = InteractiveCard(
            title="Snapshot de Configuración (JSON Local)",
            description="Guarda tu energía, suspensión, efectos visuales y arranque para revertir cambios en un clic.",
            status_badge="Preparando línea base...",
            control_type="dual_button",
            secondary_label="Guardar actual",
            control_label="Revertir original",
            badge_variant="good",
            on_secondary_action=self._handle_save_snapshot,
            on_action=self._handle_revert_snapshot,
        )
        layout.addWidget(self.snapshot_card)

        restore_card = InteractiveCard(
            title="Punto de Restauración de Windows",
            description="Crea un punto de control oficial del sistema antes de operaciones de mantenimiento.",
            status_badge="Recomendado · Admin",
            control_type="button",
            control_label="Crear respaldo",
            badge_variant="info",
            on_action=lambda: self.run_action(
                "SISTEMA",
                "Crear punto de restauración",
                'Checkpoint-Computer -Description "RalzOptimizer Backup" -RestorePointType "MODIFY_SETTINGS"',
                requires_admin=True,
            ),
        )
        layout.addWidget(restore_card)
        layout.addStretch(1)

    def update_view_data(self) -> None:
        tf = self.scan_results.get("temp_files", {})
        rb = self.scan_results.get("recycle_bin", {})
        temp_mb = float(tf.get("temp_mb", 0.0))
        temp_count = int(tf.get("temp_count", 0))
        thumb_mb = float(tf.get("thumbcache_mb", 0.0))
        thumb_count = int(tf.get("thumbcache_count", 0))
        rec_mb = float(rb.get("recycle_mb", 0.0))
        rec_count = int(rb.get("recycle_count", 0))

        total_mb = temp_mb + thumb_mb + rec_mb
        total_count = temp_count + thumb_count + rec_count

        self.status_cards["temp"].update_status(
            f"{total_mb:.1f} MB",
            f"{total_count} elementos (Papelera: {rec_mb:.1f} MB)",
            "warn" if total_mb >= 80.0 else "good",
        )

        ps = self.scan_results.get("power_and_sleep", {})
        active_scheme = ps.get("active_scheme") or {}
        scheme_name = active_scheme.get("name", "No detectado")
        self.status_cards["power"].update_status(
            scheme_name,
            "Esquema activo en Windows",
            "info" if scheme_name != "No detectado" else "neutral",
        )

        hib = self.scan_results.get("hibernation", {})
        hib_enabled = hib.get("hibernation_status") == "Enabled"
        hib_gb = hib.get("hiberfil_size_gb")
        if hib_enabled:
            hib_detail = f"hiberfil.sys (~{hib_gb} GB)" if hib_gb else "hiberfil.sys activo"
            self.status_cards["hiber"].update_status("Activada", hib_detail, "warn")
        else:
            self.status_cards["hiber"].update_status("Desactivada", "Sin consumo de hiberfil.sys", "good")

        sleep_cfg = ps.get("sleep_settings", {})
        ac_t = sleep_cfg.get("ac_timeout", "Desconocido")
        dc_t = sleep_cfg.get("dc_timeout", "Desconocido")
        self.status_cards["sleep"].update_status(
            f"CA: {ac_t}  ·  CC: {dc_t}",
            "Cargador y batería",
            "neutral",
        )

        if self.top_proc_card is not None:
            self.top_proc_card.update_processes(self.scan_results.get("top_processes", []))

        self._populate_cleanup_page()
        self._populate_performance_page()
        self._populate_startup_page()

    def _populate_cleanup_page(self) -> None:
        layout = self.page_layouts[1]
        self._clear_layout(layout)

        is_sim = self.optimizer.dry_run
        verb = "Simular" if is_sim else "Ejecutar"
        done_prefix = "Simulado" if is_sim else "Limpiado"

        tf = self.scan_results.get("temp_files", {})
        rb = self.scan_results.get("recycle_bin", {})
        temp_mb = float(tf.get("temp_mb", 0.0))
        temp_count = int(tf.get("temp_count", 0))
        thumb_mb = float(tf.get("thumbcache_mb", 0.0))
        thumb_count = int(tf.get("thumbcache_count", 0))
        rec_mb = float(rb.get("recycle_mb", 0.0))
        rec_count = int(rb.get("recycle_count", 0))

        total_mb = temp_mb + thumb_mb + rec_mb
        total_count = temp_count + thumb_count + rec_count

        layout.addWidget(self._section_heading("ACCIONES RÁPIDAS"))

        all_card = InteractiveCard(
            title="Limpieza Segura Completa",
            description="Limpia en secuencia temporales de usuario, papelera de reciclaje, caché de miniaturas y DNS.",
            status_badge=f"Recuperable: {total_mb:.2f} MB ({total_count} elementos)",
            control_type="primary_button",
            control_label=f"{verb} todo",
            badge_variant="info",
        )
        layout.addWidget(all_card)

        layout.addSpacing(4)
        layout.addWidget(self._section_heading("ELEMENTOS DETECTADOS INDIVIDUALMENTE"))

        c_temp = InteractiveCard(
            title="Archivos Temporales de Usuario (%TEMP%)",
            description="Incluye archivos y subcarpetas residuales de instaladores en tu directorio temporal.",
            status_badge=f"{temp_mb:.2f} MB · {temp_count} archivos",
            control_type="button",
            control_label=f"{verb} limpieza",
            badge_variant="warn" if temp_mb >= 50.0 else "good",
        )
        c_temp._on_action = lambda c=c_temp, mb=temp_mb: (
            self.run_action(
                "LIMPIEZA",
                f"Limpiar temporales ({mb:.2f} MB)",
                r'Remove-Item -Path "$env:TEMP\*" -Recurse -Force -ErrorAction SilentlyContinue',
            )
            and c.set_badge(f"{done_prefix} (-{mb:.1f} MB)", "sim")
        )

        c_rec = InteractiveCard(
            title="Papelera de Reciclaje de Windows",
            description="Vacía los elementos eliminados acumulados en las unidades locales del equipo.",
            status_badge=f"{rec_mb:.2f} MB · {rec_count} elementos",
            control_type="button",
            control_label=f"{verb} vaciado",
            badge_variant="warn" if rec_mb >= 50.0 else "good",
        )
        c_rec._on_action = lambda c=c_rec, mb=rec_mb: (
            self.run_action(
                "LIMPIEZA",
                f"Vaciar Papelera de Reciclaje ({mb:.2f} MB)",
                "Clear-RecycleBin -Force -ErrorAction SilentlyContinue",
            )
            and c.set_badge(f"{done_prefix} (-{mb:.1f} MB)", "sim")
        )

        c_thumb = InteractiveCard(
            title="Caché de Miniaturas del Explorador",
            description="Limpia las bases thumbcache_*.db que no estén en uso por Windows Explorer.",
            status_badge=f"{thumb_mb:.2f} MB · {thumb_count} archivos",
            control_type="button",
            control_label=f"{verb} limpieza",
            badge_variant="warn" if thumb_mb >= 25.0 else "good",
        )
        c_thumb._on_action = lambda c=c_thumb, mb=thumb_mb: (
            self.run_action(
                "LIMPIEZA",
                f"Limpiar miniaturas ({mb:.2f} MB)",
                r'Remove-Item -Path "$env:LocalAppData\Microsoft\Windows\Explorer\thumbcache_*.db" -Force -ErrorAction SilentlyContinue',
            )
            and c.set_badge(f"{done_prefix} (-{mb:.1f} MB)", "sim")
        )

        c_dns = InteractiveCard(
            title="Caché de Resolución DNS",
            description="Refresca la tabla local de nombres de dominio para agilizar respuestas de red.",
            status_badge="Servicio DNS activo",
            control_type="button",
            control_label="Vaciar DNS",
            badge_variant="neutral",
        )
        c_dns._on_action = lambda c=c_dns: (
            self.run_action("RED", "Vaciar caché DNS", "ipconfig /flushdns")
            and c.set_badge(f"{done_prefix}: DNS", "sim")
        )

        def _run_all_cleanup():
            c_temp._on_action()
            c_rec._on_action()
            c_thumb._on_action()
            c_dns._on_action()
            all_card.set_badge(f"{done_prefix} completo", "sim")

        all_card._on_action = _run_all_cleanup

        layout.addWidget(c_temp)
        layout.addWidget(c_rec)
        layout.addWidget(c_thumb)
        layout.addWidget(c_dns)
        layout.addStretch(1)

    def _populate_performance_page(self) -> None:
        layout = self.page_layouts[2]
        self._clear_layout(layout)

        ps = self.scan_results.get("power_and_sleep", {})
        schemes: List[Dict[str, Any]] = ps.get("available_schemes") or [
            {"name": "Equilibrado", "guid": "381b4222-f694-41f0-9685-ff5bb260df2e", "active": True}
        ]
        active_scheme = ps.get("active_scheme") or schemes[0]
        active_name = active_scheme.get("name", schemes[0]["name"])
        scheme_map = {s["name"]: s["guid"] for s in schemes}

        layout.addWidget(self._section_heading("ENERGÍA, SUSPENSIÓN E HIBERNACIÓN"))

        c_plan = InteractiveCard(
            title="Plan de Energía de Windows",
            description="Selecciona entre los esquemas detectados por powercfg en tu equipo.",
            status_badge=f"Activo: {active_name}",
            control_type="combo",
            control_value=list(scheme_map.keys()),
            control_label="Aplicar",
            badge_variant="info",
            selected_option=active_name,
        )
        c_plan._on_action = lambda chosen, _idx, c=c_plan, smap=scheme_map: (
            self.run_action(
                "ENERGÍA",
                f"Activar plan '{chosen}'",
                f"powercfg /setactive {smap.get(chosen, '')}",
            )
            and c.set_badge(f"{'Simulado' if self.optimizer.dry_run else 'Activo'}: {chosen}", "sim")
        )
        layout.addWidget(c_plan)

        sleep_cfg = ps.get("sleep_settings", {})
        ac_cur = sleep_cfg.get("ac_timeout", "Nunca")
        dc_cur = sleep_cfg.get("dc_timeout", "30 min")

        ac_opts = ["Nunca", "15 min", "30 min", "60 min", "120 min", "180 min"]
        if ac_cur not in ac_opts and ac_cur != "Desconocido":
            ac_opts.insert(0, ac_cur)

        dc_opts = ["15 min", "30 min", "60 min", "120 min", "180 min", "Nunca"]
        if dc_cur not in dc_opts and dc_cur != "Desconocido":
            dc_opts.insert(0, dc_cur)

        def _mins_from_label(lbl: str) -> int:
            if lbl.lower().startswith("nunca"):
                return 0
            parts = lbl.split()
            return int(parts[0]) if parts and parts[0].isdigit() else 0

        c_ac = InteractiveCard(
            title="Suspensión con Cargador (Corriente Alterna)",
            description="Minutos de inactividad antes de suspender cuando la laptop está conectada.",
            status_badge=f"Actual CA: {ac_cur}",
            control_type="combo",
            control_value=ac_opts,
            control_label="Aplicar",
            badge_variant="neutral",
            selected_option=ac_cur,
        )
        c_ac._on_action = lambda chosen, _idx, c=c_ac: (
            self.run_action(
                "ENERGÍA",
                f"Suspensión con cargador -> {chosen}",
                f"powercfg /change standby-timeout-ac {_mins_from_label(chosen)}",
            )
            and c.set_badge(f"{'Simulado' if self.optimizer.dry_run else 'CA'}: {chosen}", "sim")
        )
        layout.addWidget(c_ac)

        c_dc = InteractiveCard(
            title="Suspensión en Batería (Corriente Continua)",
            description="Minutos de inactividad antes de suspender usando únicamente la batería.",
            status_badge=f"Actual CC: {dc_cur}",
            control_type="combo",
            control_value=dc_opts,
            control_label="Aplicar",
            badge_variant="neutral",
            selected_option=dc_cur,
        )
        c_dc._on_action = lambda chosen, _idx, c=c_dc: (
            self.run_action(
                "ENERGÍA",
                f"Suspensión en batería -> {chosen}",
                f"powercfg /change standby-timeout-dc {_mins_from_label(chosen)}",
            )
            and c.set_badge(f"{'Simulado' if self.optimizer.dry_run else 'CC'}: {chosen}", "sim")
        )
        layout.addWidget(c_dc)

        hib_on = self.scan_results.get("hibernation", {}).get("hibernation_status") == "Enabled"
        c_hib = InteractiveCard(
            title="Hibernación del Sistema (hiberfil.sys)",
            description="Desactivarla ahorra varios GB en disco (requiere Administrador en ejecución real).",
            status_badge="Estado real: Activada" if hib_on else "Estado real: Desactivada",
            control_type="switch",
            control_value=hib_on,
            badge_variant="warn" if hib_on else "good",
        )
        c_hib._on_action = lambda checked, c=c_hib: (
            self.run_action(
                "ENERGÍA",
                f"{'Habilitar' if checked else 'Deshabilitar'} hibernación",
                f"powercfg /hibernate {'on' if checked else 'off'}",
                requires_admin=True,
            )
            and c.set_badge(
                f"{'Simulado' if self.optimizer.dry_run else 'Estado'}: {'Activada' if checked else 'Desactivada'}",
                "sim",
            )
        )
        layout.addWidget(c_hib)

        layout.addSpacing(4)
        layout.addWidget(self._section_heading("EFECTOS VISUALES Y MODO JUEGO"))

        vg = self.scan_results.get("visual_and_gaming", {})
        transp_on = bool(vg.get("enable_transparency", True))
        anim_on = bool(vg.get("min_animate", True))
        game_on = bool(vg.get("auto_game_mode_enabled", True))

        c_transp = InteractiveCard(
            title="Efectos de Transparencia de Windows",
            description="Activa o desactiva superficies acrílicas y Mica en barra de tareas y ventanas.",
            status_badge="Estado real: Activado" if transp_on else "Estado real: Desactivado",
            control_type="switch",
            control_value=transp_on,
            badge_variant="neutral",
        )
        c_transp._on_action = lambda checked, c=c_transp: (
            self.run_action(
                "VISUAL",
                f"{'Activar' if checked else 'Desactivar'} transparencias",
                rf'reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize" /v EnableTransparency /t REG_DWORD /d {1 if checked else 0} /f',
            )
            and c.set_badge(
                f"{'Simulado' if self.optimizer.dry_run else 'Estado'}: {'Activado' if checked else 'Desactivado'}",
                "sim",
            )
        )
        layout.addWidget(c_transp)

        c_anim = InteractiveCard(
            title="Animaciones al Minimizar y Maximizar",
            description="Controla la clave MinAnimate de WindowMetrics para transiciones instantáneas.",
            status_badge="Estado real: Activado" if anim_on else "Estado real: Desactivado",
            control_type="switch",
            control_value=anim_on,
            badge_variant="neutral",
        )
        c_anim._on_action = lambda checked, c=c_anim: (
            self.run_action(
                "VISUAL",
                f"{'Activar' if checked else 'Desactivar'} animaciones de ventana",
                rf'reg add "HKCU\Control Panel\Desktop\WindowMetrics" /v MinAnimate /t REG_SZ /d "{1 if checked else 0}" /f',
            )
            and c.set_badge(
                f"{'Simulado' if self.optimizer.dry_run else 'Estado'}: {'Activado' if checked else 'Desactivado'}",
                "sim",
            )
        )
        layout.addWidget(c_anim)

        c_game = InteractiveCard(
            title="Modo Juego Automático (Windows Game Mode)",
            description="Prioriza ciclos de CPU y GPU en juegos reduciendo tareas secundarias.",
            status_badge="Estado real: Activado" if game_on else "Estado real: Desactivado",
            control_type="switch",
            control_value=game_on,
            badge_variant="good" if game_on else "neutral",
        )
        c_game._on_action = lambda checked, c=c_game: (
            self.run_action(
                "JUEGO",
                f"{'Activar' if checked else 'Desactivar'} Modo Juego",
                rf'reg add "HKCU\Software\Microsoft\GameBar" /v AutoGameModeEnabled /t REG_DWORD /d {1 if checked else 0} /f',
            )
            and c.set_badge(
                f"{'Simulado' if self.optimizer.dry_run else 'Estado'}: {'Activado' if checked else 'Desactivado'}",
                "sim",
            )
        )
        layout.addWidget(c_game)
        layout.addStretch(1)

    def _populate_startup_page(self) -> None:
        layout = self.page_layouts[3]
        self._clear_layout(layout)

        apps: List[Dict[str, Any]] = self.scan_results.get("startup_apps", [])
        layout.addWidget(self._section_heading(f"APLICACIONES DETECTADAS EN EL ARRANQUE ({len(apps)})"))

        if not apps:
            empty_card = StatusCard(
                "Inicio limpio",
                "No se encontraron aplicaciones adicionales",
                "HKCU, HKLM y Carpeta Inicio verificados",
                "good",
            )
            layout.addWidget(empty_card)
            layout.addStretch(1)
            return

        for app in apps:
            raw_name = str(app.get("name", "Aplicación"))
            clean_name = raw_name[:-4] if raw_name.lower().endswith(".lnk") else raw_name
            source = str(app.get("source", "HKCU"))
            cmd_path = str(app.get("command", ""))
            short_path = cmd_path if len(cmd_path) <= 68 else ("..." + cmd_path[-65:])
            enabled = bool(app.get("enabled", True))
            needs_admin = source == "HKLM"
            src_tag = f"{source} · Admin" if needs_admin else source

            card = InteractiveCard(
                title=clean_name,
                description=f"Origen: {src_tag}  ·  {short_path}",
                status_badge="Habilitado" if enabled else "Deshabilitado en Windows",
                control_type="switch",
                control_value=enabled,
                badge_variant="info" if enabled else "neutral",
            )
            card.setToolTip(cmd_path)

            def _toggle_startup(checked: bool, c=card, nm=raw_name, src=source, adm=needs_admin):
                cmd = build_startup_approved_cmd(nm, src, checked)
                ok = self.run_action(
                    "ARRANQUE",
                    f"{'Habilitar' if checked else 'Deshabilitar'} '{nm}' ({src})",
                    cmd,
                    requires_admin=adm,
                )
                if ok:
                    prefix = "Simulado" if self.optimizer.dry_run else "Estado"
                    c.set_badge(f"{prefix}: {'Habilitado' if checked else 'Deshabilitado'}", "sim")

            card._on_action = _toggle_startup
            layout.addWidget(card)

        layout.addStretch(1)