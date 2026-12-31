from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import psutil
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from src.core.dry_run import DryRunManager
from src.core.optimizer import OptimizerEngine
from src.ui.widgets.cards import InteractiveCard, MetricCard, StatusCard
from src.utils.scanner import SystemScanner


class ScanWorker(QThread):
    """Runs SystemScanner in background so the UI stays responsive."""

    finished = Signal(dict)

    def run(self) -> None:
        scanner = SystemScanner()
        results = scanner.scan_all()
        self.finished.emit(results)


class MainWindow(QMainWindow):
    SECTION_META = [
        ("Dashboard", "Resumen de telemetría en vivo y diagnóstico real detectado en tu equipo"),
        ("Limpieza Segura", "Simulación segura de limpieza de archivos temporales, miniaturas y caché de red"),
        ("Rendimiento", "Configuración de energía, suspensión, hibernación y efectos visuales de Windows"),
        ("Arranque", "Programas y accesos directos detectados en el inicio automático del sistema"),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("RalzOptimizer v0.3 · Modo Seguro")
        self.resize(1140, 760)
        self.setMinimumSize(960, 650)

        self.scan_results: Dict[str, Any] = {}
        self.worker: Optional[ScanWorker] = None
        self.log_count = 0

        self.metric_cards: Dict[str, MetricCard] = {}
        self.status_cards: Dict[str, StatusCard] = {}
        self.page_layouts: Dict[int, QVBoxLayout] = {}
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)

        self.apply_stylesheet()
        self.init_ui()
        self.setup_logic()
        self.setup_telemetry()

        QTimer.singleShot(120, self.perform_scan)

    def apply_stylesheet(self) -> None:
        qss_path = Path(__file__).resolve().parent / "styles" / "style.qss"
        if qss_path.exists():
            self.setStyleSheet(qss_path.read_text(encoding="utf-8"))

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
        sidebar.setFixedWidth(230)
        sb_layout = QVBoxLayout(sidebar)
        sb_layout.setContentsMargins(16, 22, 16, 18)
        sb_layout.setSpacing(6)

        brand_title = QLabel("RalzOptimizer")
        brand_title.setObjectName("BrandTitle")
        brand_ver = QLabel("v0.3  ·  Modo Seguro")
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

        safety_box = QFrame()
        safety_box.setObjectName("SafetyBox")
        sb_box_layout = QVBoxLayout(safety_box)
        sb_box_layout.setContentsMargins(12, 10, 12, 10)
        sb_box_layout.setSpacing(3)
        st = QLabel("Protección Dry-Run")
        st.setObjectName("SafetyTitle")
        sd = QLabel("Modo simulación activo: ninguna acción modifica tu Windows real.")
        sd.setObjectName("SafetyText")
        sd.setWordWrap(True)
        sb_box_layout.addWidget(st)
        sb_box_layout.addWidget(sd)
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

        self.rescan_btn = QPushButton("↻  Re-escanear")
        self.rescan_btn.setObjectName("SecondaryBtn")
        self.rescan_btn.setFixedHeight(32)
        self.rescan_btn.setCursor(Qt.PointingHandCursor)
        self.rescan_btn.clicked.connect(self.perform_scan)

        sim_badge = QLabel("●  Modo Simulación: ACTIVO")
        sim_badge.setObjectName("SimBadge")
        sim_badge.setFixedHeight(28)

        h_layout.addLayout(title_stack)
        h_layout.addStretch()
        h_layout.addWidget(self.rescan_btn)
        h_layout.addSpacing(8)
        h_layout.addWidget(sim_badge)

        # Stacked Views inside frameless ScrollAreas
        self.stack = QStackedWidget()
        for idx in range(4):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

            page = QWidget()
            page.setObjectName("ScrollPage")
            p_layout = QVBoxLayout(page)
            p_layout.setContentsMargins(24, 18, 24, 18)
            p_layout.setSpacing(10)

            self.page_layouts[idx] = p_layout
            scroll.setWidget(page)
            self.stack.addWidget(scroll)

        self._build_dashboard_page()
        self._populate_cleanup_page()
        self._populate_performance_page()
        self._populate_startup_page()

        # Persistent Bottom Activity Log Panel
        log_panel = QFrame()
        log_panel.setObjectName("LogPanel")
        log_layout = QVBoxLayout(log_panel)
        log_layout.setContentsMargins(24, 10, 24, 14)
        log_layout.setSpacing(6)

        log_header = QHBoxLayout()
        log_title = QLabel("Registro de Actividad · Dry-Run")
        log_title.setObjectName("LogTitle")
        self.log_counter_lbl = QLabel("0 eventos")
        self.log_counter_lbl.setObjectName("LogCounter")

        clear_btn = QPushButton("Limpiar")
        clear_btn.setObjectName("GhostBtn")
        clear_btn.setFixedSize(82, 26)
        clear_btn.setCursor(Qt.PointingHandCursor)
        clear_btn.clicked.connect(self.clear_logs)

        log_header.addWidget(log_title)
        log_header.addSpacing(8)
        log_header.addWidget(self.log_counter_lbl)
        log_header.addStretch()
        log_header.addWidget(clear_btn)

        self.log_widget = QPlainTextEdit()
        self.log_widget.setObjectName("LogConsole")
        self.log_widget.setReadOnly(True)
        self.log_widget.setFixedHeight(124)
        self.log_widget.setPlaceholderText(
            "Las simulaciones y comandos exactos de Windows aparecerán aquí sin modificar tu equipo..."
        )

        log_layout.addLayout(log_header)
        log_layout.addWidget(self.log_widget)

        right_layout.addWidget(header)
        right_layout.addWidget(self.stack, 1)
        right_layout.addWidget(log_panel, 0)

        root_layout.addWidget(sidebar)
        root_layout.addWidget(right_container, 1)

    def setup_logic(self) -> None:
        self.dry_run_manager = DryRunManager(enabled=True, log_callback=self.log_message)
        self.optimizer = OptimizerEngine(dry_run=True, log_callback=self.log_message)

    def setup_telemetry(self) -> None:
        psutil.cpu_percent(interval=None)
        self.telemetry_timer = QTimer(self)
        self.telemetry_timer.timeout.connect(self.update_telemetry)
        self.telemetry_timer.start(1500)
        QTimer.singleShot(200, self.update_telemetry)

    def update_telemetry(self) -> None:
        try:
            cpu = psutil.cpu_percent(interval=None)
            cores = psutil.cpu_count(logical=True) or 1
            mem = psutil.virtual_memory()
            disk = psutil.disk_usage("C:\\")

            self.metric_cards["cpu"].update_value(cpu, f"{cores} hilos lógicos activos")
            self.metric_cards["ram"].update_value(
                mem.percent,
                f"{mem.used / (1024 ** 3):.1f} / {mem.total / (1024 ** 3):.1f} GB en uso",
            )
            self.metric_cards["disco"].update_value(
                disk.percent,
                f"{disk.used / (1024 ** 3):.0f} / {disk.total / (1024 ** 3):.0f} GB ocupados en C:",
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

    def log_message(self, action_type: str, message: str, prefix: str = "DRY-RUN") -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] [{prefix}] {action_type} | {message}"
        self.log_widget.appendPlainText(line)
        sb = self.log_widget.verticalScrollBar()
        sb.setValue(sb.maximum())
        self.log_count += 1
        self.log_counter_lbl.setText(f"{self.log_count} evento" + ("" if self.log_count == 1 else "s"))

    def simulate_command(self, category: str, action_desc: str, command: str) -> None:
        payload = f"{action_desc} | Comando: {command}"
        if self.dry_run_manager is not None:
            self.dry_run_manager.execute(category, payload)
        else:
            self.log_message(category, payload)

    def perform_scan(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return
        self.rescan_btn.setEnabled(False)
        self.rescan_btn.setText("Escaneando...")
        self.log_message("SCAN", "Analizando estado actual del sistema en modo solo lectura...", prefix="INFO")

        self.worker = ScanWorker()
        self.worker.finished.connect(self.on_scan_finished)
        self.worker.start()

    def on_scan_finished(self, results: Dict[str, Any]) -> None:
        self.scan_results = results or {}
        self.rescan_btn.setEnabled(True)
        self.rescan_btn.setText("↻  Re-escanear")

        self.update_view_data()

        tf = self.scan_results.get("temp_files", {})
        total_mb = float(tf.get("temp_mb", 0.0)) + float(tf.get("thumbcache_mb", 0.0))
        scheme = (self.scan_results.get("power_and_sleep", {}).get("active_scheme") or {}).get("name", "No detectado")
        apps_n = len(self.scan_results.get("startup_apps", []))
        self.log_message(
            "SCAN",
            f"Diagnóstico listo: {total_mb:.1f} MB temporales · Plan: {scheme} · {apps_n} app(s) en inicio",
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

    def _build_dashboard_page(self) -> None:
        layout = self.page_layouts[0]
        self._clear_layout(layout)

        layout.addWidget(self._section_heading("TELEMETRÍA EN TIEMPO REAL"))

        metrics_row = QHBoxLayout()
        metrics_row.setSpacing(12)
        self.metric_cards = {
            "cpu": MetricCard("Uso de CPU", 0.0, "Calculando carga..."),
            "ram": MetricCard("Memoria RAM", 0.0, "Calculando memoria..."),
            "disco": MetricCard("Disco Principal (C:)", 0.0, "Calculando espacio..."),
        }
        for card in self.metric_cards.values():
            metrics_row.addWidget(card)
        layout.addLayout(metrics_row)

        layout.addSpacing(4)
        layout.addWidget(self._section_heading("DIAGNÓSTICO DETECTADO EN EL EQUIPO"))

        grid = QGridLayout()
        grid.setSpacing(12)
        self.status_cards = {
            "temp": StatusCard("Temporales y Caché", "Escaneando...", "Analizando %TEMP%", "neutral"),
            "power": StatusCard("Plan de Energía Activo", "Escaneando...", "Consultando powercfg", "neutral"),
            "hiber": StatusCard("Hibernación del Sistema", "Escaneando...", "Consultando estado", "neutral"),
            "sleep": StatusCard("Suspensión (CA / Batería)", "Escaneando...", "Consultando tiempos", "neutral"),
        }
        grid.addWidget(self.status_cards["temp"], 0, 0)
        grid.addWidget(self.status_cards["power"], 0, 1)
        grid.addWidget(self.status_cards["hiber"], 1, 0)
        grid.addWidget(self.status_cards["sleep"], 1, 1)
        layout.addLayout(grid)

        layout.addSpacing(4)
        layout.addWidget(self._section_heading("RESPALDO PREVENTIVO"))

        restore_card = InteractiveCard(
            title="Punto de Restauración del Sistema",
            description="Crea un punto de control de Windows antes de aplicar cualquier cambio de configuración.",
            status_badge="Recomendado",
            control_type="primary_button",
            control_label="Crear respaldo",
            badge_variant="good",
            on_action=lambda: self.simulate_command(
                "SISTEMA",
                "Crear punto de restauración",
                'Checkpoint-Computer -Description "RalzOptimizer Backup" -RestorePointType "MODIFY_SETTINGS"',
            ),
        )
        layout.addWidget(restore_card)
        layout.addStretch(1)

    def update_view_data(self) -> None:
        tf = self.scan_results.get("temp_files", {})
        temp_mb = float(tf.get("temp_mb", 0.0))
        temp_count = int(tf.get("temp_count", 0))
        thumb_mb = float(tf.get("thumbcache_mb", 0.0))
        thumb_count = int(tf.get("thumbcache_count", 0))
        total_mb = temp_mb + thumb_mb
        total_count = temp_count + thumb_count

        self.status_cards["temp"].update_status(
            f"{total_mb:.1f} MB",
            f"{total_count} archivos detectados",
            "warn" if total_mb >= 50.0 else "good",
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

        self._populate_cleanup_page()
        self._populate_performance_page()
        self._populate_startup_page()

    def _populate_cleanup_page(self) -> None:
        layout = self.page_layouts[1]
        self._clear_layout(layout)

        tf = self.scan_results.get("temp_files", {})
        temp_mb = float(tf.get("temp_mb", 0.0))
        temp_count = int(tf.get("temp_count", 0))
        thumb_mb = float(tf.get("thumbcache_mb", 0.0))
        thumb_count = int(tf.get("thumbcache_count", 0))
        total_mb = temp_mb + thumb_mb
        total_count = temp_count + thumb_count

        layout.addWidget(self._section_heading("ACCIONES RÁPIDAS"))

        all_card = InteractiveCard(
            title="Limpieza Segura Completa",
            description="Ejecuta en secuencia la limpieza de temporales de usuario, caché de miniaturas y caché DNS.",
            status_badge=f"Recuperable: {total_mb:.2f} MB ({total_count} archivos)",
            control_type="primary_button",
            control_label="Simular todo",
            badge_variant="info",
        )

        layout.addWidget(all_card)
        layout.addSpacing(4)
        layout.addWidget(self._section_heading("ELEMENTOS DETECTADOS INDIVIDUALMENTE"))

        c_temp = InteractiveCard(
            title="Archivos Temporales de Usuario (%TEMP%)",
            description="Elimina archivos residuales de instaladores y procesos cerrados en tu carpeta temporal.",
            status_badge=f"{temp_mb:.2f} MB · {temp_count} archivos",
            control_type="button",
            control_label="Simular limpieza",
            badge_variant="warn" if temp_mb >= 30.0 else "good",
        )
        c_temp. _on_action = lambda c=c_temp, mb=temp_mb: (
            c.set_badge(f"Simulado (-{mb:.1f} MB)", "sim"),
            self.simulate_command(
                "LIMPIEZA",
                f"Limpiar temporales ({mb:.2f} MB)",
                r'Remove-Item -Path "$env:TEMP\*" -Recurse -Force -ErrorAction SilentlyContinue',
            ),
        )

        c_thumb = InteractiveCard(
            title="Caché de Miniaturas del Explorador",
            description="Limpia únicamente las bases thumbcache_*.db sin tocar configuraciones del Explorador.",
            status_badge=f"{thumb_mb:.2f} MB · {thumb_count} archivos",
            control_type="button",
            control_label="Simular limpieza",
            badge_variant="warn" if thumb_mb >= 20.0 else "good",
        )
        c_thumb._on_action = lambda c=c_thumb, mb=thumb_mb: (
            c.set_badge(f"Simulado (-{mb:.1f} MB)", "sim"),
            self.simulate_command(
                "LIMPIEZA",
                f"Limpiar miniaturas ({mb:.2f} MB)",
                r'Remove-Item -Path "$env:LocalAppData\Microsoft\Windows\Explorer\thumbcache_*.db" -Force -ErrorAction SilentlyContinue',
            ),
        )

        c_dns = InteractiveCard(
            title="Caché de Resolución DNS",
            description="Vacía las rutas DNS en memoria para refrescar conexiones lentas o dominios cambiados.",
            status_badge="Servicio DNS listo",
            control_type="button",
            control_label="Vaciar DNS",
            badge_variant="neutral",
        )
        c_dns._on_action = lambda c=c_dns: (
            c.set_badge("Simulado: DNS vaciado", "sim"),
            self.simulate_command("RED", "Vaciar caché DNS", "ipconfig /flushdns"),
        )

        def _run_all_cleanup():
            c_temp._on_action()
            c_thumb._on_action()
            c_dns._on_action()
            all_card.set_badge("Simulación completa ejecutada", "sim")

        all_card._on_action = _run_all_cleanup

        layout.addWidget(c_temp)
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
            description="Selecciona el esquema real detectado por powercfg para priorizar potencia o batería.",
            status_badge=f"Activo: {active_name}",
            control_type="combo",
            control_value=list(scheme_map.keys()),
            control_label="Aplicar",
            badge_variant="info",
            selected_option=active_name,
        )
        c_plan._on_action = lambda chosen, _idx, c=c_plan, smap=scheme_map: (
            c.set_badge(f"Simulado: {chosen}", "sim"),
            self.simulate_command(
                "ENERGÍA",
                f"Activar plan '{chosen}'",
                f"powercfg /setactive {smap.get(chosen, 'GUID_DESCONOCIDO')}",
            ),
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
            description="Tiempo de inactividad antes de entrar en suspensión cuando la laptop está enchufada.",
            status_badge=f"Actual CA: {ac_cur}",
            control_type="combo",
            control_value=ac_opts,
            control_label="Aplicar",
            badge_variant="neutral",
            selected_option=ac_cur,
        )
        c_ac._on_action = lambda chosen, _idx, c=c_ac: (
            c.set_badge(f"Simulado CA: {chosen}", "sim"),
            self.simulate_command(
                "ENERGÍA",
                f"Suspensión con cargador -> {chosen}",
                f"powercfg /change standby-timeout-ac {_mins_from_label(chosen)}",
            ),
        )
        layout.addWidget(c_ac)

        c_dc = InteractiveCard(
            title="Suspensión en Batería (Corriente Continua)",
            description="Tiempo de inactividad antes de suspender el equipo usando únicamente la batería.",
            status_badge=f"Actual CC: {dc_cur}",
            control_type="combo",
            control_value=dc_opts,
            control_label="Aplicar",
            badge_variant="neutral",
            selected_option=dc_cur,
        )
        c_dc._on_action = lambda chosen, _idx, c=c_dc: (
            c.set_badge(f"Simulado CC: {chosen}", "sim"),
            self.simulate_command(
                "ENERGÍA",
                f"Suspensión en batería -> {chosen}",
                f"powercfg /change standby-timeout-dc {_mins_from_label(chosen)}",
            ),
        )
        layout.addWidget(c_dc)

        hib_on = self.scan_results.get("hibernation", {}).get("hibernation_status") == "Enabled"
        c_hib = InteractiveCard(
            title="Hibernación del Sistema (hiberfil.sys)",
            description="Desactivarla libera varios GB en C: cuando prefieres apagado normal o suspensión.",
            status_badge="Estado real: Activada" if hib_on else "Estado real: Desactivada",
            control_type="switch",
            control_value=hib_on,
            badge_variant="warn" if hib_on else "good",
        )
        c_hib._on_action = lambda checked, c=c_hib: (
            c.set_badge("Simulado: Activada" if checked else "Simulado: Desactivada", "sim"),
            self.simulate_command(
                "ENERGÍA",
                f"{'Habilitar' if checked else 'Deshabilitar'} hibernación",
                f"powercfg /hibernate {'on' if checked else 'off'}",
            ),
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
            description="Controla los efectos acrílicos y Mica en ventanas y barra de tareas (sin romper fuentes).",
            status_badge="Estado real: Activado" if transp_on else "Estado real: Desactivado",
            control_type="switch",
            control_value=transp_on,
            badge_variant="neutral",
        )
        c_transp._on_action = lambda checked, c=c_transp: (
            c.set_badge("Simulado: Activado" if checked else "Simulado: Desactivado", "sim"),
            self.simulate_command(
                "VISUAL",
                f"{'Activar' if checked else 'Desactivar'} transparencias",
                rf'reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize" /v EnableTransparency /t REG_DWORD /d {1 if checked else 0} /f',
            ),
        )
        layout.addWidget(c_transp)

        c_anim = InteractiveCard(
            title="Animaciones al Minimizar y Maximizar",
            description="Desactivarlas hace que las ventanas abran y cambien de forma instantánea.",
            status_badge="Estado real: Activado" if anim_on else "Estado real: Desactivado",
            control_type="switch",
            control_value=anim_on,
            badge_variant="neutral",
        )
        c_anim._on_action = lambda checked, c=c_anim: (
            c.set_badge("Simulado: Activado" if checked else "Simulado: Desactivado", "sim"),
            self.simulate_command(
                "VISUAL",
                f"{'Activar' if checked else 'Desactivar'} animaciones de ventana",
                rf'reg add "HKCU\Control Panel\Desktop\WindowMetrics" /v MinAnimate /t REG_SZ /d "{1 if checked else 0}" /f',
            ),
        )
        layout.addWidget(c_anim)

        c_game = InteractiveCard(
            title="Modo Juego Automático (Windows Game Mode)",
            description="Prioriza recursos de CPU y GPU para juegos reduciendo actividad en segundo plano.",
            status_badge="Estado real: Activado" if game_on else "Estado real: Desactivado",
            control_type="switch",
            control_value=game_on,
            badge_variant="good" if game_on else "neutral",
        )
        c_game._on_action = lambda checked, c=c_game: (
            c.set_badge("Simulado: Activado" if checked else "Simulado: Desactivado", "sim"),
            self.simulate_command(
                "JUEGO",
                f"{'Activar' if checked else 'Desactivar'} Modo Juego",
                rf'reg add "HKCU\Software\Microsoft\GameBar" /v AutoGameModeEnabled /t REG_DWORD /d {1 if checked else 0} /f',
            ),
        )
        layout.addWidget(c_game)
        layout.addStretch(1)

    def _populate_startup_page(self) -> None:
        layout = self.page_layouts[3]
        self._clear_layout(layout)

        apps: List[Dict[str, Any]] = self.scan_results.get("startup_apps", [])
        layout.addWidget(self._section_heading(f"APLICACIONES EN EL INICIO ({len(apps)} DETECTADAS)"))

        if not apps:
            empty_card = StatusCard(
                "Inicio limpio",
                "No se detectaron entradas adicionales",
                "Registro HKCU/HKLM y Carpeta Inicio revisados",
                "good",
            )
            layout.addWidget(empty_card)
            layout.addStretch(1)
            return

        for app in apps:
            raw_name = str(app.get("name", "Aplicación"))
            clean_name = raw_name[:-4] if raw_name.lower().endswith(".lnk") else raw_name
            source = str(app.get("source", "Registro"))
            cmd_path = str(app.get("command", ""))
            short_path = cmd_path if len(cmd_path) <= 68 else ("..." + cmd_path[-65:])
            enabled = bool(app.get("enabled", True))

            card = InteractiveCard(
                title=clean_name,
                description=f"Origen: {source}  ·  {short_path}",
                status_badge="Habilitado al iniciar" if enabled else "Deshabilitado",
                control_type="switch",
                control_value=enabled,
                badge_variant="info" if enabled else "neutral",
            )
            card.setToolTip(cmd_path)

            def _toggle_startup(checked: bool, c=card, nm=raw_name, src=source, path=cmd_path):
                c.set_badge("Simulado: Habilitado" if checked else "Simulado: Deshabilitado", "sim")
                if src in ("HKCU", "HKLM"):
                    root = r"HKCU\Software\Microsoft\Windows\CurrentVersion\Run" if src == "HKCU" else r"HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run"
                    if checked:
                        sim_cmd = rf'reg add "{root}" /v "{nm}" /t REG_SZ /d "{path}" /f'
                    else:
                        sim_cmd = rf'reg delete "{root}" /v "{nm}" /f'
                else:
                    action_verb = "Restaurar acceso directo en" if checked else "Mover a respaldo fuera de"
                    sim_cmd = f'# {action_verb} Carpeta Inicio: "{path}"'
                self.simulate_command(
                    "ARRANQUE",
                    f"{'Habilitar' if checked else 'Deshabilitar'} '{nm}' ({src})",
                    sim_cmd,
                )

            card._on_action = _toggle_startup
            layout.addWidget(card)

        layout.addStretch(1)