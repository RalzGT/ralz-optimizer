import ctypes
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

import psutil
from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.catalogs import (
    BLOATWARE_ITEMS,
    PRIVACY_TWEAKS,
    WINDOWS_SERVICES,
    WINGET_APPS,
    WINGET_UPGRADE_ALL_CMD,
    build_service_disable_cmd,
    build_service_restore_cmd,
    build_winget_install_cmd,
)
from src.core.optimizer import OptimizerEngine
from src.core.state import build_startup_approved_cmd
from src.ui.widgets.cards import (
    AppCatalogCard,
    InteractiveCard,
    MetricCard,
    RiskActionCard,
    StatusCard,
    TaskProgressBanner,
    TopProcessesCard,
)
from src.utils.scanner import SystemScanner
from src.utils.paths import get_logs_dir, get_resource_path
from src.utils.telemetry import TelemetryProvider


def enable_windows_dark_titlebar(hwnd: int) -> None:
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
    finished = Signal(dict)

    def run(self) -> None:
        scanner = SystemScanner()
        self.finished.emit(scanner.scan_all())


class BatchActionWorker(QThread):
    """Executes one or multiple whitelisted actions off the GUI thread so Windows never marks Not Responding."""

    item_started = Signal(int, int, str)
    log_signal = Signal(str, str, str)
    item_done = Signal(str, bool)
    batch_finished = Signal(int, int)

    def __init__(self, optimizer: OptimizerEngine, tasks: List[Dict[str, Any]]):
        super().__init__()
        self.optimizer = optimizer
        self.tasks = tasks

    def run(self) -> None:
        ok_count = 0
        total = len(self.tasks)
        for idx, task in enumerate(self.tasks):
            self.item_started.emit(idx, total, str(task.get("description", "Operación")))
            res = self.optimizer.execute_action(
                category=task["category"],
                description=task["description"],
                command=task["command"],
                requires_admin=bool(task.get("requires_admin", False)),
                log_override=lambda cat, msg, pref: self.log_signal.emit(cat, msg, pref),
            )
            succeeded = bool(res.get("ok"))
            if succeeded:
                ok_count += 1
            if task.get("item_id"):
                self.item_done.emit(str(task["item_id"]), succeeded)

        self.batch_finished.emit(ok_count, total)


class MainWindow(QMainWindow):
    SECTION_META = [
        ("Dashboard", "Telemetría en vivo, procesos activos, diagnóstico real y respaldos en 1 clic"),
        ("Limpieza Segura", "Limpieza controlada de archivos temporales, papelera, miniaturas y caché DNS"),
        ("Rendimiento", "Gestión de planes de energía, tiempos de suspensión, hibernación y efectos visuales"),
        ("Arranque", "Control reversible de aplicaciones en Registro (HKCU/HKLM) y Carpeta de Inicio"),
        ("Privacidad y Servicios", "Apagado reversible de telemetría y servicios opcionales con indicador de riesgo"),
        ("Quitar Bloatware", "Desinstalación de apps preinstaladas, OneDrive y Edge (protegiendo WebView2)"),
        ("Instalar Apps (Winget)", "Catálogo curado estilo Chris Titus WinUtil para instalar programas en 1 clic"),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("RalzOptimizer v0.5.1 · Suite de Optimización Segura")
        self.resize(1200, 830)
        self.setMinimumSize(1020, 690)

        self.scan_results: Dict[str, Any] = {}
        self.worker: Optional[ScanWorker] = None
        self.batch_worker: Optional[BatchActionWorker] = None
        self._banner_run_id = 0
        self.log_count = 0

        self.selected_winget_ids: Set[str] = set()
        self.winget_category_filter: str = "Todas"
        self.winget_search_query: str = ""
        self.app_cards_by_id: Dict[str, AppCatalogCard] = {}
        self.install_selected_btn: Optional[QPushButton] = None

        self.metric_cards: Dict[str, MetricCard] = {}
        self.status_cards: Dict[str, StatusCard] = {}
        self.top_proc_card: Optional[TopProcessesCard] = None
        self.snapshot_card: Optional[InteractiveCard] = None
        self.restore_card: Optional[InteractiveCard] = None
        self.task_banner: Optional[TaskProgressBanner] = None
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
        qss_path = get_resource_path("src/ui/styles/style.qss")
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

        # 1. Fixed Left Sidebar (Monochromatic geometric glyphs)
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(242)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(16, 20, 16, 16)
        sb_layout.setSpacing(4)

        brand_title = QLabel("RalzOptimizer")
        brand_title.setObjectName("BrandTitle")
        brand_ver = QLabel("v0.5.1  ·  Async & Progress UI")
        brand_ver.setObjectName("BrandVersion")

        sb_layout.addWidget(brand_title)
        sb_layout.addWidget(brand_ver)
        sb_layout.addSpacing(14)

        nav_lbl = QLabel("MÓDULOS DEL SISTEMA")
        nav_lbl.setObjectName("NavSectionLabel")
        sb_layout.addWidget(nav_lbl)
        sb_layout.addSpacing(2)

        nav_items = [
            "◈   Dashboard",
            "✧   Limpieza Segura",
            "◉   Rendimiento",
            "▸   Arranque",
            "❖   Privacidad y Servicios",
            "⌫   Quitar Bloatware",
            "⊞   Instalar Apps",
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
            f"Permisos: {priv_txt}\nLista blanca verificada. Ningún cambio modifica Windows en modo simulación."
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

        # Global Background Task Progress Banner
        self.task_banner = TaskProgressBanner()

        # 7 Stacked Views
        self.stack = QStackedWidget()
        for idx in range(len(self.SECTION_META)):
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
        self._populate_privacy_services_page()
        self._populate_bloatware_page()
        self._populate_apps_page()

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
        self.log_widget.setFixedHeight(118)
        self.log_widget.setPlaceholderText(
            "Los diagnósticos y comandos validados contra la lista blanca aparecerán aquí..."
        )

        log_layout.addLayout(log_header)
        log_layout.addWidget(self.log_widget)

        right_layout.addWidget(header)
        right_layout.addWidget(self.task_banner)
        right_layout.addWidget(self.stack, 1)
        right_layout.addWidget(log_panel, 0)

        root_layout.addWidget(sidebar)
        root_layout.addWidget(right_container, 1)

    def is_batch_running(self) -> bool:
        return self.batch_worker is not None and self.batch_worker.isRunning()

    def confirm_high_risk_if_live(self, title: str, impact: str) -> bool:
        if self.optimizer.dry_run:
            return True
        box = QMessageBox(self)
        box.setWindowTitle("Confirmar Acción de Riesgo Alto")
        box.setIcon(QMessageBox.Warning)
        box.setText(
            f"Estás a punto de ejecutar en MODO REAL:\n{title}\n\n"
            f"Impacto a considerar:\n{impact}\n\n"
            "¿Deseas continuar?"
        )
        btn_cancel = box.addButton("Cancelar", QMessageBox.RejectRole)
        btn_go = box.addButton("Sí, ejecutar ahora", QMessageBox.AcceptRole)
        box.setDefaultButton(btn_cancel)
        enable_windows_dark_titlebar(int(box.winId()))
        box.exec()
        return box.clickedButton() == btn_go

    def toggle_execution_mode(self) -> None:
        if self.is_batch_running():
            self.log_message("COLA", "Espera a que termine la operación actual antes de cambiar de modo.", "INFO")
            return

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
                "• Tu snapshot de energía, servicios, privacidad y arranque está guardado en backups/.\n"
                "• Modificar servicios del sistema o políticas HKLM requiere abrir la app como Administrador."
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
            self.log_message("SEGURIDAD", f"Modo Ejecución Real habilitado (Permisos: {priv_txt})", "MODO")
        else:
            self.optimizer.set_dry_run(True)
            self.mode_btn.setText("●  Modo Simulación: ACTIVO")
            self.mode_btn.setObjectName("SimBadge")
            self.safety_title_lbl.setText("Protección Dry-Run Activa")
            self.safety_desc_lbl.setText(
                f"Permisos: {priv_txt}\nLista blanca verificada. Ningún cambio modifica Windows en modo simulación."
            )
            self.log_message("SEGURIDAD", "Modo Simulación (Dry-Run) reactivado. Sistema protegido.", "MODO")

        self.mode_btn.style().unpolish(self.mode_btn)
        self.mode_btn.style().polish(self.mode_btn)
        self._populate_cleanup_page()
        self._populate_privacy_services_page()
        self._populate_bloatware_page()
        self._populate_apps_page()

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
        log_dir = get_logs_dir()
        fname = f"sesion_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        out_file = log_dir / fname
        out_file.write_text(content + "\n", encoding="utf-8")
        self.log_message("LOGS", f"Registro exportado en {out_file}", "INFO")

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

    def run_batch_async(
        self,
        tasks: List[Dict[str, Any]],
        on_item_done: Optional[Callable[[str, bool], None]] = None,
        on_all_done: Optional[Callable[[int, int], None]] = None,
    ) -> bool:
        if not tasks:
            return False
        if self.is_batch_running():
            self.log_message("COLA", "Ya hay una operación en segundo plano en curso; espera a que termine.", "INFO")
            return False

        self._banner_run_id += 1
        current_run_id = self._banner_run_id
        is_sim = self.optimizer.dry_run

        if self.task_banner is not None:
            self.task_banner.start_batch(total=len(tasks), is_dry_run=is_sim)

        self.batch_worker = BatchActionWorker(self.optimizer, tasks)
        self.batch_worker.log_signal.connect(self.log_message)
        if self.task_banner is not None:
            self.batch_worker.item_started.connect(self.task_banner.update_step)
        if on_item_done:
            self.batch_worker.item_done.connect(on_item_done)

        def _handle_batch_complete(ok_n: int, tot: int):
            if self.task_banner is not None:
                self.task_banner.finish_batch(ok_n, tot, is_dry_run=is_sim)
                hide_ms = 2600 if is_sim else 4500
                QTimer.singleShot(
                    hide_ms,
                    lambda rid=current_run_id: (
                        self.task_banner.setVisible(False)
                        if (self.task_banner is not None and rid == self._banner_run_id and not self.is_batch_running())
                        else None
                    ),
                )
            if on_all_done:
                on_all_done(ok_n, tot)

        self.batch_worker.batch_finished.connect(_handle_batch_complete)
        self.batch_worker.start()
        return True

    def perform_scan(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        self.rescan_btn.setEnabled(False)
        self.rescan_btn.setText("Escaneando...")
        self.log_message("SCAN", "Analizando hardware, servicios, bloatware y catálogo Winget...", prefix="INFO")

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
        bloat_map = self.scan_results.get("bloatware", {})
        bloat_n = sum(1 for present in bloat_map.values() if present)
        svcs_map = self.scan_results.get("services", {})
        active_svcs = sum(1 for s in svcs_map.values() if s.get("exists") and not s.get("disabled"))
        installed_wg = len(self.scan_results.get("winget", {}).get("installed_ids", []))

        self.log_message(
            "SCAN",
            f"Listo: {total_mb:.1f} MB limpiables · {active_svcs} servicios opcionales activos · "
            f"{bloat_n} paquetes bloatware detectados · {installed_wg}/{len(WINGET_APPS)} apps del catálogo ya instaladas",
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
        self.log_message(
            "SNAPSHOT",
            "Energía, servicios, políticas de privacidad y arranque guardados en backups/saved_state.json",
            "INFO",
        )

    def _handle_revert_snapshot(self) -> None:
        snap = self.optimizer.state.load_active_snapshot()
        if not snap:
            self.log_message("SNAPSHOT", "No existe snapshot previo para restaurar.", "ERROR")
            return
        actions = self.optimizer.state.build_revert_actions(
            current_scan=self.scan_results,
            include_unchanged_admin=self.optimizer.dry_run,
        )
        if not actions:
            self.log_message("SNAPSHOT", "No hay cambios pendientes por revertir.", "INFO")
            return

        mode_word = "simulados" if self.optimizer.dry_run else "aplicados"
        self.run_batch_async(
            actions,
            on_all_done=lambda ok_n, _tot: (
                self.snapshot_card.set_badge(f"Revertido ({ok_n} ajustes {mode_word})", "sim")
                if self.snapshot_card is not None
                else None
            ),
        )

    def _handle_create_restore_point(self) -> None:
        task = {
            "item_id": "vss_restore",
            "category": "SISTEMA",
            "description": "Crear Punto de Restauración en Windows (VSS)",
            "command": 'Checkpoint-Computer -Description "RalzOptimizer Backup" -RestorePointType "MODIFY_SETTINGS"',
            "requires_admin": True,
        }

        def _done(ok_n: int, _tot: int):
            if self.restore_card is not None:
                if self.restore_card.primary_btn is not None:
                    self.restore_card.primary_btn.setEnabled(True)
                    self.restore_card.primary_btn.setText("Crear respaldo")
                if ok_n > 0:
                    lbl = "Simulado: Punto VSS" if self.optimizer.dry_run else "Punto creado ✓"
                    self.restore_card.set_badge(lbl, "sim")
                else:
                    self.restore_card.set_badge("Error o requiere Admin", "warn")

        started = self.run_batch_async([task], on_all_done=_done)
        if started and self.restore_card is not None:
            self.restore_card.set_badge("Creando en segundo plano...", "info")
            if self.restore_card.primary_btn is not None:
                self.restore_card.primary_btn.setEnabled(False)
                self.restore_card.primary_btn.setText("Creando...")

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
            title="Snapshot de Configuración (Energía, Servicios, Privacidad y Arranque)",
            description="Respalda el estado real detectado en un JSON local para revertir tus ajustes en un clic.",
            status_badge="Preparando línea base...",
            control_type="dual_button",
            secondary_label="Guardar actual",
            control_label="Revertir original",
            badge_variant="good",
            on_secondary_action=self._handle_save_snapshot,
            on_action=self._handle_revert_snapshot,
        )
        layout.addWidget(self.snapshot_card)

        self.restore_card = InteractiveCard(
            title="Punto de Restauración de Windows",
            description="Crea un punto de restauración oficial en segundo plano sin congelar la ventana (15-30 s).",
            status_badge="Recomendado · Admin",
            control_type="button",
            control_label="Crear respaldo",
            badge_variant="info",
            on_action=self._handle_create_restore_point,
        )
        layout.addWidget(self.restore_card)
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
        self._populate_privacy_services_page()
        self._populate_bloatware_page()
        self._populate_apps_page()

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
            description="Limpia en segundo plano temporales libres, papelera de reciclaje, miniaturas y caché DNS.",
            status_badge=f"Recuperable: {total_mb:.2f} MB ({total_count} elementos)",
            control_type="primary_button",
            control_label=f"{verb} todo",
            badge_variant="info",
        )
        layout.addWidget(all_card)

        layout.addSpacing(4)
        layout.addWidget(self._section_heading("ELEMENTOS DETECTADOS INDIVIDUALMENTE"))

        t_temp = {
            "item_id": "clean_temp",
            "category": "LIMPIEZA",
            "description": f"Limpiar archivos temporales disponibles ({temp_mb:.2f} MB)",
            "command": r'Remove-Item -Path "$env:TEMP\*" -Recurse -Force -ErrorAction SilentlyContinue; exit 0',
            "requires_admin": False,
        }
        t_rec = {
            "item_id": "clean_recycle",
            "category": "LIMPIEZA",
            "description": f"Vaciar Papelera de Reciclaje ({rec_mb:.2f} MB)",
            "command": "Clear-RecycleBin -Force -ErrorAction SilentlyContinue; exit 0",
            "requires_admin": False,
        }
        t_thumb = {
            "item_id": "clean_thumb",
            "category": "LIMPIEZA",
            "description": f"Limpiar caché de miniaturas libre ({thumb_mb:.2f} MB)",
            "command": r'Remove-Item -Path "$env:LocalAppData\Microsoft\Windows\Explorer\thumbcache_*.db" -Force -ErrorAction SilentlyContinue; exit 0',
            "requires_admin": False,
        }
        t_dns = {
            "item_id": "clean_dns",
            "category": "RED",
            "description": "Vaciar caché de resolución DNS",
            "command": "ipconfig /flushdns",
            "requires_admin": False,
        }

        c_temp = InteractiveCard(
            title="Archivos Temporales de Usuario (%TEMP%)",
            description="Elimina archivos y subcarpetas residuales omitiendo automáticamente los que estén en uso.",
            status_badge=f"{temp_mb:.2f} MB · {temp_count} archivos",
            control_type="button",
            control_label=f"{verb} limpieza",
            badge_variant="warn" if temp_mb >= 50.0 else "good",
        )
        c_rec = InteractiveCard(
            title="Papelera de Reciclaje de Windows",
            description="Vacía los elementos eliminados acumulados en las unidades locales del equipo.",
            status_badge=f"{rec_mb:.2f} MB · {rec_count} elementos",
            control_type="button",
            control_label=f"{verb} vaciado",
            badge_variant="warn" if rec_mb >= 50.0 else "good",
        )
        c_thumb = InteractiveCard(
            title="Caché de Miniaturas del Explorador",
            description="Limpia las bases thumbcache_*.db que no estén bloqueadas por Windows Explorer.",
            status_badge=f"{thumb_mb:.2f} MB · {thumb_count} archivos",
            control_type="button",
            control_label=f"{verb} limpieza",
            badge_variant="warn" if thumb_mb >= 25.0 else "good",
        )
        c_dns = InteractiveCard(
            title="Caché de Resolución DNS",
            description="Refresca la tabla local de nombres de dominio para agilizar respuestas de red.",
            status_badge="Servicio DNS activo",
            control_type="button",
            control_label="Vaciar DNS",
            badge_variant="neutral",
        )

        card_Lookup = {
            "clean_temp": (c_temp, f"{done_prefix} ✓"),
            "clean_recycle": (c_rec, f"{done_prefix} ✓"),
            "clean_thumb": (c_thumb, f"{done_prefix} ✓"),
            "clean_dns": (c_dns, f"{done_prefix}: DNS ✓"),
        }

        def _on_clean_item(item_id: str, ok: bool):
            if ok and item_id in card_Lookup:
                target_card, badge_txt = card_Lookup[item_id]
                target_card.set_badge(badge_txt, "sim")

        c_temp._on_action = lambda: self.run_batch_async([t_temp], on_item_done=_on_clean_item)
        c_rec._on_action = lambda: self.run_batch_async([t_rec], on_item_done=_on_clean_item)
        c_thumb._on_action = lambda: self.run_batch_async([t_thumb], on_item_done=_on_clean_item)
        c_dns._on_action = lambda: self.run_batch_async([t_dns], on_item_done=_on_clean_item)

        all_card._on_action = lambda: self.run_batch_async(
            [t_temp, t_rec, t_thumb, t_dns],
            on_item_done=_on_clean_item,
            on_all_done=lambda ok_n, tot: all_card.set_badge(f"{done_prefix} ({ok_n}/{tot}) ✓", "sim"),
        )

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
        layout.addWidget(
            self._section_heading(
                f"APLICACIONES EN EL ARRANQUE ({len(apps)}) · REABRE EL ADMIN. DE TAREAS PARA VER CAMBIOS EXTERNOS"
            )
        )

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

    def _populate_privacy_services_page(self) -> None:
        layout = self.page_layouts[4]
        self._clear_layout(layout)

        is_sim = self.optimizer.dry_run
        priv_map = self.scan_results.get("privacy_tweaks", {})
        svc_map = self.scan_results.get("services", {})

        preset_card = InteractiveCard(
            title="Perfil Recomendado de Privacidad y Telemetría (Solo Riesgo Bajo)",
            description="Aplica en segundo plano las políticas anti-telemetría y apaga únicamente los servicios de Riesgo Bajo.",
            status_badge="Reversible con Snapshot",
            control_type="primary_button",
            control_label="Simular perfil seguro" if is_sim else "Aplicar perfil seguro",
            badge_variant="good",
        )
        layout.addWidget(preset_card)

        layout.addSpacing(4)
        layout.addWidget(self._section_heading("POLÍTICAS DE TELEMETRÍA Y PRIVACIDAD (REGISTRO)"))

        preset_tasks: List[Dict[str, Any]] = []
        preset_cards: Dict[str, RiskActionCard] = {}

        for item in PRIVACY_TWEAKS:
            pid = item["id"]
            st = priv_map.get(pid, {})
            is_opt = bool(st.get("optimized", False))
            adm_note = " · Admin" if item["requires_admin"] else ""
            status_txt = f"Privacidad aplicada{adm_note}" if is_opt else f"Telemetría activa{adm_note}"
            status_var = "good" if is_opt else "warn"

            card = RiskActionCard(
                title=item["title"],
                what_it_does=item["what_it_does"],
                impact=item["impact"],
                risk=item["risk"],
                status_text=status_txt,
                status_variant=status_var,
                primary_label="Simular bloqueo" if is_sim else "Bloquear telemetría",
                secondary_label="Restaurar",
            )

            def _apply_priv(c=card, it=item):
                ok = self.run_action(
                    "PRIVACIDAD",
                    f"Aplicar: {it['title']}",
                    it["apply_cmd"],
                    requires_admin=it["requires_admin"],
                )
                if ok:
                    c.set_status("Simulado: Bloqueado" if self.optimizer.dry_run else "Privacidad aplicada", "sim")

            def _restore_priv(c=card, it=item):
                ok = self.run_action(
                    "PRIVACIDAD",
                    f"Restaurar por defecto: {it['title']}",
                    it["restore_cmd"],
                    requires_admin=it["requires_admin"],
                )
                if ok:
                    c.set_status("Simulado: Restaurado" if self.optimizer.dry_run else "Valor por defecto", "neutral")

            card._on_primary = _apply_priv
            card._on_secondary = _restore_priv
            if item["risk"] == "bajo":
                tid = f"priv_{pid}"
                preset_tasks.append(
                    {
                        "item_id": tid,
                        "category": "PRIVACIDAD",
                        "description": f"Aplicar: {item['title']}",
                        "command": item["apply_cmd"],
                        "requires_admin": item["requires_admin"],
                    }
                )
                preset_cards[tid] = card
            layout.addWidget(card)

        layout.addSpacing(6)
        layout.addWidget(self._section_heading("SERVICIOS OPCIONALES DE WINDOWS (EXCLUYE SERVICIOS CRÍTICOS)"))

        start_es = {
            "automatic": "Automático",
            "manual": "Manual",
            "disabled": "Deshabilitado",
        }

        for svc in WINDOWS_SERVICES:
            sname = svc["name"]
            sinfo = svc_map.get(sname, {"exists": True, "status": "stopped", "start_type": "manual", "disabled": False})
            exists = bool(sinfo.get("exists", True))

            if not exists:
                status_txt = "No instalado en esta edición"
                status_var = "neutral"
            elif sinfo.get("disabled"):
                status_txt = "Deshabilitado · Detenido"
                status_var = "good"
            else:
                run_lbl = "En ejecución" if sinfo.get("status") == "running" else "Detenido"
                st_lbl = start_es.get(str(sinfo.get("start_type", "manual")), "Manual")
                status_txt = f"{run_lbl} · {st_lbl} · Admin"
                status_var = "warn" if sinfo.get("status") == "running" else "neutral"

            card = RiskActionCard(
                title=svc["title"],
                what_it_does=svc["what_it_does"],
                impact=svc["impact"],
                risk=svc["risk"],
                status_text=status_txt,
                status_variant=status_var,
                primary_label=("Simular apagado" if is_sim else "Deshabilitar") if exists else "No presente",
                secondary_label=f"Restaurar ({svc['default_start']})" if exists else None,
                primary_enabled=exists,
            )

            def _disable_svc(c=card, sv=svc):
                task = {
                    "item_id": f"svc_{sv['name']}",
                    "category": "SERVICIOS",
                    "description": f"Deshabilitar servicio {sv['name']}",
                    "command": build_service_disable_cmd(sv["name"]),
                    "requires_admin": True,
                }
                self.run_batch_async(
                    [task],
                    on_item_done=lambda _id, ok, cref=c: (
                        cref.set_status(
                            "Simulado: Deshabilitado" if self.optimizer.dry_run else "Deshabilitado ✓",
                            "sim",
                        )
                        if ok
                        else None
                    ),
                )

            def _restore_svc(c=card, sv=svc):
                task = {
                    "item_id": f"svc_rest_{sv['name']}",
                    "category": "SERVICIOS",
                    "description": f"Restaurar servicio {sv['name']} ({sv['default_start']})",
                    "command": build_service_restore_cmd(sv["name"], sv["default_start"]),
                    "requires_admin": True,
                }
                self.run_batch_async(
                    [task],
                    on_item_done=lambda _id, ok, cref=c, st_def=sv["default_start"]: (
                        cref.set_status(
                            f"{'Simulado' if self.optimizer.dry_run else 'Restaurado'}: {st_def}",
                            "neutral",
                        )
                        if ok
                        else None
                    ),
                )

            card._on_primary = _disable_svc
            card._on_secondary = _restore_svc
            if exists and svc["risk"] == "bajo":
                tid = f"svc_{sname}"
                preset_tasks.append(
                    {
                        "item_id": tid,
                        "category": "SERVICIOS",
                        "description": f"Deshabilitar servicio {sname}",
                        "command": build_service_disable_cmd(sname),
                        "requires_admin": True,
                    }
                )
                preset_cards[tid] = card
            layout.addWidget(card)

        def _run_low_risk_preset():
            self.run_batch_async(
                preset_tasks,
                on_item_done=lambda tid, ok: (
                    preset_cards[tid].set_status(
                        "Simulado: Aplicado" if self.optimizer.dry_run else "Aplicado ✓",
                        "sim",
                    )
                    if ok and tid in preset_cards
                    else None
                ),
                on_all_done=lambda ok_n, tot: preset_card.set_badge(
                    f"{'Simulado' if self.optimizer.dry_run else 'Aplicado'} ({ok_n}/{tot})",
                    "sim",
                ),
            )

        preset_card._on_action = _run_low_risk_preset
        layout.addStretch(1)

    def _populate_bloatware_page(self) -> None:
        layout = self.page_layouts[5]
        self._clear_layout(layout)

        is_sim = self.optimizer.dry_run
        bloat_map = self.scan_results.get("bloatware", {})
        detected_low = [
            b for b in BLOATWARE_ITEMS if b["risk"] == "bajo" and bloat_map.get(b["id"], False)
        ]

        batch_card = InteractiveCard(
            title="Limpieza Rápida de Bloatware UWP (Solo Riesgo Bajo Detectado)",
            description="Desinstala únicamente las aplicaciones preinstaladas de Riesgo Bajo presentes en tu equipo (no toca Xbox, OneDrive ni Edge).",
            status_badge=f"{len(detected_low)} paquetes de riesgo bajo detectados",
            control_type="primary_button",
            control_label="Simular lote seguro" if is_sim else "Desinstalar lote seguro",
            badge_variant="info" if detected_low else "good",
        )
        layout.addWidget(batch_card)

        layout.addSpacing(4)
        layout.addWidget(self._section_heading("PAQUETES PREINSTALADOS Y COMPONENTES DETECTADOS"))

        low_tasks_cards: Dict[str, RiskActionCard] = {}

        for item in BLOATWARE_ITEMS:
            bid = item["id"]
            is_present = bool(bloat_map.get(bid, False))
            risk = item["risk"]

            if is_present:
                st_txt = "Instalado en tu equipo" + (" · Admin" if item["requires_admin"] else "")
                st_var = "warn" if risk != "bajo" else "info"
            else:
                st_txt = "Limpio · No instalado"
                st_var = "good"

            btn_style = "DangerBtn" if risk == "alto" else "SecondaryBtn"
            can_click = is_present or is_sim
            btn_lbl = "Simular desinstalación" if is_sim else ("Desinstalar" if is_present else "No instalado")

            card = RiskActionCard(
                title=item["title"],
                what_it_does=item["what_it_does"],
                impact=item["impact"],
                risk=risk,
                status_text=st_txt,
                status_variant=st_var,
                primary_label=btn_lbl,
                primary_style=btn_style,
                primary_enabled=can_click,
            )

            def _uninstall_one(c=card, it=item):
                if it["risk"] == "alto" and not self.confirm_high_risk_if_live(it["title"], it["impact"]):
                    return
                task = {
                    "item_id": it["id"],
                    "category": "BLOATWARE",
                    "description": f"Desinstalar {it['title']}",
                    "command": it["command"],
                    "requires_admin": it["requires_admin"],
                }
                self.run_batch_async(
                    [task],
                    on_item_done=lambda _id, ok, card_ref=c: (
                        card_ref.set_status(
                            "Simulado: Desinstalado" if self.optimizer.dry_run else "Desinstalado ✓",
                            "sim",
                        )
                        if ok
                        else None
                    ),
                )

            card._on_primary = _uninstall_one
            if risk == "bajo" and (is_present or is_sim):
                low_tasks_cards[bid] = card
            layout.addWidget(card)

        def _uninstall_low_batch():
            targets = [
                b for b in BLOATWARE_ITEMS if b["risk"] == "bajo" and (bloat_map.get(b["id"], False) or self.optimizer.dry_run)
            ]
            tasks = [
                {
                    "item_id": b["id"],
                    "category": "BLOATWARE",
                    "description": f"Desinstalar {b['title']}",
                    "command": b["command"],
                    "requires_admin": b["requires_admin"],
                }
                for b in targets
            ]
            self.run_batch_async(
                tasks,
                on_item_done=lambda item_id, ok: (
                    low_tasks_cards[item_id].set_status(
                        "Simulado: Desinstalado" if self.optimizer.dry_run else "Desinstalado ✓",
                        "sim",
                    )
                    if ok and item_id in low_tasks_cards
                    else None
                ),
                on_all_done=lambda ok_n, tot: batch_card.set_badge(
                    f"{'Simulado' if self.optimizer.dry_run else 'Completado'}: {ok_n}/{tot}",
                    "sim",
                ),
            )

        batch_card._on_action = _uninstall_low_batch
        layout.addStretch(1)

    def _populate_apps_page(self) -> None:
        layout = self.page_layouts[6]
        self._clear_layout(layout)
        self.app_cards_by_id.clear()

        is_sim = self.optimizer.dry_run
        wg_info = self.scan_results.get("winget", {})
        wg_ok = wg_info.get("winget_available", True)
        installed_set = set(wg_info.get("installed_ids", []))

        toolbar = QFrame()
        toolbar.setObjectName("ToolbarCard")
        tb_layout = QVBoxLayout(toolbar)
        tb_layout.setContentsMargins(16, 12, 16, 12)
        tb_layout.setSpacing(10)

        row_top = QHBoxLayout()
        row_top.setSpacing(10)

        search_in = QLineEdit()
        search_in.setObjectName("SearchInput")
        search_in.setPlaceholderText("🔍  Filtrar catálogo por nombre, descripción o ID (ej. Everything, PowerToys, 7zip)...")
        search_in.setText(self.winget_search_query)
        search_in.setFixedHeight(32)
        search_in.textChanged.connect(self._on_winget_search_changed)

        btn_clear_sel = QPushButton("Limpiar selección")
        btn_clear_sel.setObjectName("GhostBtn")
        btn_clear_sel.setFixedHeight(32)
        btn_clear_sel.setCursor(Qt.PointingHandCursor)
        btn_clear_sel.clicked.connect(self._clear_winget_selection)

        btn_upgrade = QPushButton("↻  Actualizar todas (winget upgrade)")
        btn_upgrade.setObjectName("SecondaryBtn")
        btn_upgrade.setFixedHeight(32)
        btn_upgrade.setCursor(Qt.PointingHandCursor)
        btn_upgrade.clicked.connect(self._run_winget_upgrade_all)

        verb = "Simular instalación" if is_sim else "Instalar seleccionadas"
        self.install_selected_btn = QPushButton(f"⊞  {verb} ({len(self.selected_winget_ids)})")
        self.install_selected_btn.setObjectName("PrimaryBtn")
        self.install_selected_btn.setFixedHeight(32)
        self.install_selected_btn.setEnabled(len(self.selected_winget_ids) > 0)
        self.install_selected_btn.setCursor(Qt.PointingHandCursor)
        self.install_selected_btn.clicked.connect(self._install_selected_winget_apps)

        row_top.addWidget(search_in, 1)
        row_top.addWidget(btn_clear_sel)
        row_top.addWidget(btn_upgrade)
        row_top.addWidget(self.install_selected_btn)

        row_cats = QHBoxLayout()
        row_cats.setSpacing(8)
        cat_group = QButtonGroup(toolbar)
        cat_group.setExclusive(True)

        categories = ["Todas", "Navegadores", "Utilidades", "Multimedia y Gaming", "Desarrollo"]
        for cat in categories:
            pill = QPushButton(cat)
            pill.setObjectName("FilterPill")
            pill.setCheckable(True)
            pill.setChecked(self.winget_category_filter == cat)
            pill.setCursor(Qt.PointingHandCursor)
            pill.clicked.connect(lambda _c=False, cname=cat: self._on_winget_category_changed(cname))
            cat_group.addButton(pill)
            row_cats.addWidget(pill)

        row_cats.addStretch()
        wg_status_lbl = QLabel(
            f"Motor Winget detectado · {len(installed_set)} instaladas en tu PC"
            if wg_ok
            else "Aviso: Winget no detectado en PATH (disponible solo simulación)"
        )
        wg_status_lbl.setObjectName("CardDesc")
        row_cats.addWidget(wg_status_lbl)

        tb_layout.addLayout(row_top)
        tb_layout.addLayout(row_cats)
        layout.addWidget(toolbar)

        self.apps_grid_host = QWidget()
        self.apps_grid_layout = QGridLayout(self.apps_grid_host)
        self.apps_grid_layout.setContentsMargins(0, 4, 0, 0)
        self.apps_grid_layout.setSpacing(10)
        layout.addWidget(self.apps_grid_host)
        layout.addStretch(1)

        self._rebuild_apps_grid()

    def _rebuild_apps_grid(self) -> None:
        if not hasattr(self, "apps_grid_layout"):
            return
        self._clear_layout(self.apps_grid_layout)
        self.app_cards_by_id.clear()

        installed_set = set(self.scan_results.get("winget", {}).get("installed_ids", []))
        q = self.winget_search_query.strip().lower()
        cat = self.winget_category_filter

        filtered = [
            app
            for app in WINGET_APPS
            if (cat == "Todas" or app["category"] == cat)
            and (
                not q
                or q in app["name"].lower()
                or q in app["desc"].lower()
                or q in app["id"].lower()
            )
        ]

        if not filtered:
            empty = QLabel("No hay aplicaciones que coincidan con ese filtro.")
            empty.setObjectName("CardDesc")
            self.apps_grid_layout.addWidget(empty, 0, 0)
            return

        for idx, app in enumerate(filtered):
            pkg_id = app["id"]
            card = AppCatalogCard(
                pkg_id=pkg_id,
                name=app["name"],
                category=app["category"],
                description=app["desc"],
                installed=pkg_id in installed_set,
                selected=pkg_id in self.selected_winget_ids,
            )
            card.selection_changed.connect(self._on_app_card_toggled)
            self.app_cards_by_id[pkg_id] = card
            self.apps_grid_layout.addWidget(card, idx // 2, idx % 2)

        self.apps_grid_layout.setColumnStretch(0, 1)
        self.apps_grid_layout.setColumnStretch(1, 1)

    def _on_app_card_toggled(self, pkg_id: str, checked: bool) -> None:
        if checked:
            self.selected_winget_ids.add(pkg_id)
        else:
            self.selected_winget_ids.discard(pkg_id)
        self._refresh_winget_install_btn()

    def _refresh_winget_install_btn(self) -> None:
        if self.install_selected_btn is None:
            return
        n = len(self.selected_winget_ids)
        verb = "Simular instalación" if self.optimizer.dry_run else "Instalar seleccionadas"
        self.install_selected_btn.setText(f"⊞  {verb} ({n})")
        self.install_selected_btn.setEnabled(n > 0 and not self.is_batch_running())

    def _on_winget_search_changed(self, text: str) -> None:
        self.winget_search_query = text
        self._rebuild_apps_grid()

    def _on_winget_category_changed(self, category: str) -> None:
        self.winget_category_filter = category
        self._rebuild_apps_grid()

    def _clear_winget_selection(self) -> None:
        self.selected_winget_ids.clear()
        for card in self.app_cards_by_id.values():
            card.set_selected_silent(False)
        self._refresh_winget_install_btn()

    def _install_selected_winget_apps(self) -> None:
        if not self.selected_winget_ids:
            return
        app_lookup = {a["id"]: a["name"] for a in WINGET_APPS}
        ordered_ids = [a["id"] for a in WINGET_APPS if a["id"] in self.selected_winget_ids]

        tasks = [
            {
                "item_id": pid,
                "category": "WINGET",
                "description": f"Instalar {app_lookup.get(pid, pid)} ({pid})",
                "command": build_winget_install_cmd(pid),
                "requires_admin": False,
            }
            for pid in ordered_ids
        ]

        def _on_each(pkg_id: str, ok: bool):
            if ok and pkg_id in self.app_cards_by_id:
                lbl = "Simulada" if self.optimizer.dry_run else "Instalada ✓"
                self.app_cards_by_id[pkg_id].mark_simulated_or_installed(lbl)

        def _on_finished(ok_n: int, tot: int):
            mode_lbl = "simuladas" if self.optimizer.dry_run else "instaladas"
            self.log_message("WINGET", f"Cola finalizada: {ok_n}/{tot} aplicaciones {mode_lbl}.", "INFO")
            self._refresh_winget_install_btn()

        started = self.run_batch_async(tasks, on_item_done=_on_each, on_all_done=_on_finished)
        if started and self.install_selected_btn is not None:
            self.install_selected_btn.setEnabled(False)
            self.install_selected_btn.setText(f"Instalando ({len(tasks)})...")

    def _run_winget_upgrade_all(self) -> None:
        task = {
            "item_id": "upgrade_all",
            "category": "WINGET",
            "description": "Actualizar aplicaciones instaladas con Winget",
            "command": WINGET_UPGRADE_ALL_CMD,
            "requires_admin": False,
        }
        self.run_batch_async([task])