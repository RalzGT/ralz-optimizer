from typing import Any, Callable, Dict, List, Optional

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


def _refresh_style(widget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()


class FluentProgressBar(QWidget):
    """Custom painted Windows 11 progress bar with smooth shimmer and step fill."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(6)
        self._progress = 0.0
        self._indeterminate = True
        self._finished_state = ""
        self._phase = 0.0

        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(30)
        self._anim_timer.timeout.connect(self._tick)

    def start_busy(self, indeterminate: bool = True, progress: float = 0.0) -> None:
        self._finished_state = ""
        self._indeterminate = indeterminate
        self._progress = max(0.0, min(1.0, progress))
        if not self._anim_timer.isActive():
            self._anim_timer.start()
        self.update()

    def set_step_progress(self, current_index: int, total: int) -> None:
        self._finished_state = ""
        if total <= 1:
            self._indeterminate = True
            self._progress = 0.0
        else:
            self._indeterminate = False
            base = current_index / float(total)
            active_slice = 0.35 / float(total)
            self._progress = max(0.08, min(0.96, base + active_slice))
        if not self._anim_timer.isActive():
            self._anim_timer.start()
        self.update()

    def finish(self, all_ok: bool = True) -> None:
        self._anim_timer.stop()
        self._indeterminate = False
        self._progress = 1.0
        self._finished_state = "ok" if all_ok else "warn"
        self.update()

    def _tick(self) -> None:
        self._phase = (self._phase + 0.024) % 1.0
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w = float(self.width())
        h = float(self.height())
        r = h / 2.0

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor("#222834")))
        painter.drawRoundedRect(QRectF(0.0, 0.0, w, h), r, r)

        if self._finished_state == "ok":
            painter.setBrush(QBrush(QColor("#10b981")))
            painter.drawRoundedRect(QRectF(0.0, 0.0, w, h), r, r)
        elif self._finished_state == "warn":
            painter.setBrush(QBrush(QColor("#f59e0b")))
            painter.drawRoundedRect(QRectF(0.0, 0.0, w, h), r, r)
        elif self._indeterminate:
            seg_w = max(70.0, w * 0.30)
            travel = w + seg_w
            x = (self._phase * travel) - seg_w
            vis_x = max(0.0, x)
            vis_end = min(w, x + seg_w)
            if vis_end > vis_x:
                painter.setBrush(QBrush(QColor("#0ea5e9")))
                painter.drawRoundedRect(QRectF(vis_x, 0.0, vis_end - v_x if False else vis_end - vis_x, h), r, r)
        else:
            fill_w = max(h, w * self._progress)
            painter.setBrush(QBrush(QColor("#0078D4")))
            painter.drawRoundedRect(QRectF(0.0, 0.0, fill_w, h), r, r)

            if fill_w > 24.0:
                hi_w = min(95.0, fill_w * 0.45)
                hx = (self._phase * (fill_w + hi_w)) - hi_w
                v_x = max(0.0, hx)
                v_end = min(fill_w, hx + hi_w)
                if v_end > v_x:
                    painter.setBrush(QBrush(QColor("#38bdf8")))
                    painter.drawRoundedRect(QRectF(v_x, 0.0, v_end - v_x, h), r, r)

        painter.end()


class TaskProgressBanner(QFrame):
    """Top sliding progress banner for Winget installs, System Restore, and batch operations."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("TaskBanner")
        self.setProperty("state", "running")
        self.setFixedHeight(54)
        self.setVisible(False)

        self._elapsed_sec = 0
        self._current_step = 1
        self._total = 1
        self._is_dry_run = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 9, 24, 10)
        layout.setSpacing(7)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)

        self.title_lbl = QLabel("Procesando operación...")
        self.title_lbl.setObjectName("TaskBannerTitle")

        self.meta_lbl = QLabel("00:00s")
        self.meta_lbl.setObjectName("TaskBannerMeta")
        self.meta_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        top_row.addWidget(self.title_lbl, 1)
        top_row.addWidget(self.meta_lbl, 0)

        self.bar = FluentProgressBar(self)

        layout.addLayout(top_row)
        layout.addWidget(self.bar)

        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._tick_clock)

    @staticmethod
    def _fmt_time(seconds: int) -> str:
        mins, rem = divmod(max(0, seconds), 60)
        return f"{mins:02d}:{rem:02d}s"

    def _update_meta_text(self) -> None:
        prefix = (
            f"Paso {self._current_step} de {self._total}  ·  "
            if self._total > 1
            else "Trabajando en segundo plano  ·  "
        )
        self.meta_lbl.setText(f"{prefix}{self._fmt_time(self._elapsed_sec)}")

    def _tick_clock(self) -> None:
        self._elapsed_sec += 1
        self._update_meta_text()

    def start_batch(self, total: int, is_dry_run: bool) -> None:
        self._elapsed_sec = 0
        self._current_step = 1
        self._total = max(1, total)
        self._is_dry_run = is_dry_run

        self.setProperty("state", "running")
        _refresh_style(self)
        self._update_meta_text()
        self.bar.start_busy(indeterminate=(self._total <= 1), progress=0.0)

        self._clock_timer.stop()
        if not is_dry_run:
            self._clock_timer.start()
        self.setVisible(True)

    def update_step(self, index: int, total: int, description: str) -> None:
        self._current_step = index + 1
        self._total = max(1, total)
        verb = "Simulando" if self._is_dry_run else "Ejecutando"
        step_tag = f" ({self._current_step}/{self._total})" if self._total > 1 else ""
        self.title_lbl.setText(f"⟳  {verb}{step_tag}: {description}...")
        self._update_meta_text()
        self.bar.set_step_progress(index, self._total)

    def finish_batch(self, ok_count: int, total: int, is_dry_run: bool) -> None:
        self._clock_timer.stop()
        all_ok = ok_count == total
        self.bar.finish(all_ok=all_ok)
        self.setProperty("state", "done_ok" if all_ok else "done_warn")
        _refresh_style(self)

        mode_lbl = "Simulación completada" if is_dry_run else "Operación finalizada"
        icon = "✓" if all_ok else "▲"
        self.title_lbl.setText(f"{icon}  {mode_lbl}: {ok_count}/{total} completada(s) sin bloquear el sistema")
        self.meta_lbl.setText(f"Duración: {self._fmt_time(self._elapsed_sec)}")


class ToggleSwitch(QCheckBox):
    """Windows 11 style pill toggle switch painted natively."""

    def __init__(self, checked: bool = False, parent=None):
        super().__init__(parent)
        self.setChecked(bool(checked))
        self.setFixedSize(44, 24)
        self.setCursor(Qt.PointingHandCursor)
        self._hovered = False

    def sizeHint(self) -> QSize:
        return QSize(44, 24)

    def hitButton(self, pos) -> bool:
        return self.contentsRect().contains(pos)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
        radius = rect.height() / 2.0

        if self.isChecked():
            bg = QColor("#1484db" if self._hovered else "#0078D4")
            border = QColor("#38bdf8" if self._hovered else "#1484db")
            knob_x = self.width() - 21.0
            knob_color = QColor("#ffffff")
        else:
            bg = QColor("#2f2f3b" if self._hovered else "#23232c")
            border = QColor("#525266" if self._hovered else "#3f3f4e")
            knob_x = 3.0
            knob_color = QColor("#d4d4d8")

        painter.setPen(QPen(border, 1.1))
        painter.setBrush(QBrush(bg))
        painter.drawRoundedRect(rect, radius, radius)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(knob_color))
        painter.drawEllipse(QRectF(knob_x, 3.0, 18.0, 18.0))
        painter.end()


class MetricCard(QFrame):
    def __init__(self, title: str, percentage: float = 0.0, detail: str = ""):
        super().__init__()
        self.setObjectName("MetricCard")
        self.setFixedHeight(114)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 13, 18, 13)
        layout.setSpacing(7)

        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("MetricTitle")

        self.percentage_label = QLabel(f"{percentage:.1f}%")
        self.percentage_label.setObjectName("MetricValue")
        self.percentage_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        top_row.addWidget(self.title_label)
        top_row.addStretch()
        top_row.addWidget(self.percentage_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("MetricBar")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setFixedHeight(6)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setProperty("level", "normal")

        self.detail_label = QLabel(detail)
        self.detail_label.setObjectName("MetricDetail")

        layout.addLayout(top_row)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.detail_label)

        self.update_value(percentage, detail)

    def update_value(self, percentage: float, detail: Optional[str] = None) -> None:
        val = max(0.0, min(100.0, float(percentage)))
        self.percentage_label.setText(f"{val:.1f}%")
        self.progress_bar.setValue(int(round(val)))

        level = "high" if val >= 88.0 else ("warn" if val >= 72.0 else "normal")
        if self.progress_bar.property("level") != level:
            self.progress_bar.setProperty("level", level)
            _refresh_style(self.progress_bar)

        if detail is not None:
            self.detail_label.setText(detail)


class StatusCard(QFrame):
    def __init__(self, title: str, value: str, status: str, variant: str = "neutral"):
        super().__init__()
        self.setObjectName("StatusCard")
        self.setFixedHeight(96)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 11, 18, 11)
        layout.setSpacing(5)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("StatusTitle")

        self.value_label = QLabel(value)
        self.value_label.setObjectName("StatusValue")

        badge_row = QHBoxLayout()
        badge_row.setContentsMargins(0, 0, 0, 0)
        self.badge_label = QLabel(status)
        self.badge_label.setObjectName("CardBadge")
        self.badge_label.setProperty("variant", variant)
        self.badge_label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        badge_row.addWidget(self.badge_label)
        badge_row.addStretch()

        layout.addWidget(self.title_label)
        layout.addWidget(self.value_label)
        layout.addLayout(badge_row)

    def update_status(self, value: str, status: str, variant: str = "neutral") -> None:
        self.value_label.setText(value)
        self.badge_label.setText(status)
        self.badge_label.setProperty("variant", variant)
        _refresh_style(self.badge_label)


class TopProcessesCard(QFrame):
    def __init__(self):
        super().__init__()
        self.setObjectName("InteractiveCard")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(18, 13, 18, 13)
        self._layout.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel("Top 5 Aplicaciones por Consumo de RAM")
        title.setObjectName("CardTitle")
        badge = QLabel("Solo lectura · Agrupado por proceso")
        badge.setObjectName("CardBadge")
        badge.setProperty("variant", "neutral")
        badge.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        header.addWidget(title)
        header.addWidget(badge)
        header.addStretch()
        self._layout.addLayout(header)

        self._grid = QGridLayout()
        self._grid.setHorizontalSpacing(14)
        self._grid.setVerticalSpacing(6)
        self._layout.addLayout(self._grid)
        self.update_processes([])

    def update_processes(self, processes: List[Dict[str, Any]]) -> None:
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not processes:
            lbl = QLabel("Analizando procesos activos...")
            lbl.setObjectName("CardDesc")
            self._grid.addWidget(lbl, 0, 0)
            return

        max_mb = max((float(p.get("ram_mb", 1.0)) for p in processes), default=1.0)
        for row, proc in enumerate(processes):
            name = str(proc.get("name", "Proceso"))
            inst = int(proc.get("instances", 1))
            mb = float(proc.get("ram_mb", 0.0))
            pct = float(proc.get("ram_percent", 0.0))

            name_lbl = QLabel(f"{name}  ({inst})" if inst > 1 else name)
            name_lbl.setObjectName("ProcName")
            name_lbl.setMinimumWidth(190)

            bar = QProgressBar()
            bar.setObjectName("ProcBar")
            bar.setRange(0, 100)
            bar.setValue(max(4, min(100, int((mb / max(1.0, max_mb)) * 100))))
            bar.setFixedHeight(6)
            bar.setTextVisible(False)

            val_lbl = QLabel(f"{mb:,.0f} MB  ({pct:.1f}%)")
            val_lbl.setObjectName("ProcValue")
            val_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            val_lbl.setMinimumWidth(125)

            self._grid.addWidget(name_lbl, row, 0)
            self._grid.addWidget(bar, row, 1)
            self._grid.addWidget(val_lbl, row, 2)

        self._grid.setColumnStretch(1, 1)


class InteractiveCard(QFrame):
    clicked = Signal()

    def __init__(
        self,
        title: str,
        description: str,
        status_badge: str,
        control_type: str = "button",
        control_value: Any = None,
        control_label: str = "Aplicar",
        on_action: Optional[Callable] = None,
        badge_variant: str = "neutral",
        selected_option: Optional[str] = None,
        secondary_label: Optional[str] = None,
        on_secondary_action: Optional[Callable] = None,
    ):
        super().__init__()
        self.setObjectName("InteractiveCard")
        self.setMinimumHeight(78)
        self.setMaximumHeight(96)

        self._on_action = on_action
        self._on_secondary_action = on_secondary_action

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 13, 18, 13)
        layout.setSpacing(16)

        left_layout = QVBoxLayout()
        left_layout.setSpacing(4)

        title_row = QHBoxLayout()
        title_row.setSpacing(10)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("CardTitle")

        self.badge_label = QLabel(status_badge)
        self.badge_label.setObjectName("CardBadge")
        self.badge_label.setProperty("variant", badge_variant)
        self.badge_label.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

        title_row.addWidget(self.title_label)
        title_row.addWidget(self.badge_label)
        title_row.addStretch()

        self.desc_label = QLabel(description)
        self.desc_label.setObjectName("CardDesc")
        self.desc_label.setWordWrap(True)

        left_layout.addLayout(title_row)
        left_layout.addWidget(self.desc_label)

        right_layout = QHBoxLayout()
        right_layout.setSpacing(8)
        right_layout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        self.switch_widget: Optional[ToggleSwitch] = None
        self.combo_widget: Optional[QComboBox] = None
        self.primary_btn: Optional[QPushButton] = None
        self.secondary_btn: Optional[QPushButton] = None

        if control_type in ("button", "primary_button"):
            btn = QPushButton(control_label)
            btn.setObjectName("PrimaryBtn" if control_type == "primary_button" else "SecondaryBtn")
            btn.setFixedHeight(32)
            btn.setMinimumWidth(138)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(self._handle_button)
            self.primary_btn = btn
            right_layout.addWidget(btn)

        elif control_type == "dual_button":
            btn_sec = QPushButton(secondary_label or "Guardar actual")
            btn_sec.setObjectName("SecondaryBtn")
            btn_sec.setFixedHeight(32)
            btn_sec.setMinimumWidth(122)
            btn_sec.setCursor(Qt.PointingHandCursor)
            btn_sec.clicked.connect(self._handle_secondary_button)
            self.secondary_btn = btn_sec

            btn_pri = QPushButton(control_label or "Revertir original")
            btn_pri.setObjectName("PrimaryBtn")
            btn_pri.setFixedHeight(32)
            btn_pri.setMinimumWidth(132)
            btn_pri.setCursor(Qt.PointingHandCursor)
            btn_pri.clicked.connect(self._handle_button)
            self.primary_btn = btn_pri

            right_layout.addWidget(btn_sec)
            right_layout.addWidget(btn_pri)

        elif control_type == "switch":
            is_on = bool(control_value)
            self.state_label = QLabel("Activo" if is_on else "Inactivo")
            self.state_label.setObjectName("SwitchStateLabel")

            sw = ToggleSwitch(checked=is_on)
            self.switch_widget = sw
            sw.clicked.connect(self._handle_switch)

            right_layout.addWidget(self.state_label)
            right_layout.addWidget(sw)

        elif control_type == "combo":
            options: List[str] = list(control_value) if isinstance(control_value, (list, tuple)) else []
            combo = QComboBox()
            combo.setObjectName("CardCombo")
            combo.setFixedHeight(32)
            combo.setMinimumWidth(168)
            combo.addItems(options)
            if selected_option and selected_option in options:
                combo.setCurrentText(selected_option)
            self.combo_widget = combo

            btn = QPushButton(control_label or "Aplicar")
            btn.setObjectName("SecondaryBtn")
            btn.setFixedHeight(32)
            btn.setFixedWidth(92)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(self._handle_combo)
            self.primary_btn = btn

            right_layout.addWidget(combo)
            right_layout.addWidget(btn)

        layout.addLayout(left_layout, 1)
        layout.addLayout(right_layout, 0)

    def _handle_button(self) -> None:
        self.clicked.emit()
        if self._on_action:
            self._on_action()

    def _handle_secondary_button(self) -> None:
        if self._on_secondary_action:
            self._on_secondary_action()

    def _handle_switch(self, checked: bool) -> None:
        self.state_label.setText("Activo" if checked else "Inactivo")
        self.clicked.emit()
        if self._on_action:
            try:
                self._on_action(checked)
            except TypeError:
                self._on_action()

    def _handle_combo(self) -> None:
        self.clicked.emit()
        if self._on_action and self.combo_widget is not None:
            try:
                self._on_action(self.combo_widget.currentText(), self.combo_widget.currentIndex())
            except TypeError:
                self._on_action()

    def set_badge(self, text: str, variant: str = "neutral") -> None:
        self.badge_label.setText(text)
        self.badge_label.setProperty("variant", variant)
        _refresh_style(self.badge_label)


class RiskActionCard(QFrame):
    RISK_LABELS = {
        "bajo": "● Riesgo Bajo",
        "medio": "▲ Riesgo Medio",
        "alto": "◆ Riesgo Alto",
    }

    def __init__(
        self,
        title: str,
        what_it_does: str,
        impact: str,
        risk: str,
        status_text: str,
        status_variant: str = "neutral",
        primary_label: str = "Aplicar",
        primary_style: str = "SecondaryBtn",
        on_primary: Optional[Callable] = None,
        secondary_label: Optional[str] = None,
        on_secondary: Optional[Callable] = None,
        primary_enabled: bool = True,
    ):
        super().__init__()
        self.setObjectName("RiskCard")
        self.setMinimumHeight(98)

        self._on_primary = on_primary
        self._on_secondary = on_secondary

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 13, 18, 13)
        layout.setSpacing(16)

        left_col = QVBoxLayout()
        left_col.setSpacing(4)

        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        self.title_lbl = QLabel(title)
        self.title_lbl.setObjectName("CardTitle")

        risk_key = risk.lower() if risk.lower() in self.RISK_LABELS else "bajo"
        self.risk_badge = QLabel(self.RISK_LABELS[risk_key])
        self.risk_badge.setObjectName("RiskBadge")
        self.risk_badge.setProperty("risk", risk_key)
        self.risk_badge.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

        self.status_badge = QLabel(status_text)
        self.status_badge.setObjectName("CardBadge")
        self.status_badge.setProperty("variant", status_variant)
        self.status_badge.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

        top_row.addWidget(self.title_lbl)
        top_row.addWidget(self.risk_badge)
        top_row.addWidget(self.status_badge)
        top_row.addStretch()

        what_lbl = QLabel(f"Qué hace: {what_it_does}")
        what_lbl.setObjectName("CardDesc")
        what_lbl.setWordWrap(True)

        impact_lbl = QLabel(f"Impacto en el equipo: {impact}")
        impact_lbl.setObjectName("ImpactText")
        impact_lbl.setProperty("risk", risk_key)
        impact_lbl.setWordWrap(True)

        left_col.addLayout(top_row)
        left_col.addWidget(what_lbl)
        left_col.addWidget(impact_lbl)

        right_col = QHBoxLayout()
        right_col.setSpacing(8)
        right_col.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        if secondary_label:
            self.sec_btn = QPushButton(secondary_label)
            self.sec_btn.setObjectName("GhostBtn")
            self.sec_btn.setFixedHeight(32)
            self.sec_btn.setMinimumWidth(98)
            self.sec_btn.setCursor(Qt.PointingHandCursor)
            self.sec_btn.clicked.connect(lambda: self._on_secondary() if self._on_secondary else None)
            right_col.addWidget(self.sec_btn)

        self.pri_btn = QPushButton(primary_label)
        self.pri_btn.setObjectName(primary_style)
        self.pri_btn.setFixedHeight(32)
        self.pri_btn.setMinimumWidth(134)
        self.pri_btn.setEnabled(primary_enabled)
        self.pri_btn.setCursor(Qt.PointingHandCursor if primary_enabled else Qt.ArrowCursor)
        self.pri_btn.clicked.connect(lambda: self._on_primary() if self._on_primary else None)
        right_col.addWidget(self.pri_btn)

        layout.addLayout(left_col, 1)
        layout.addLayout(right_col, 0)

    def set_status(self, text: str, variant: str = "sim") -> None:
        self.status_badge.setText(text)
        self.status_badge.setProperty("variant", variant)
        _refresh_style(self.status_badge)


class AppCatalogCard(QFrame):
    selection_changed = Signal(str, bool)

    def __init__(
        self,
        pkg_id: str,
        name: str,
        category: str,
        description: str,
        installed: bool = False,
        selected: bool = False,
    ):
        super().__init__()
        self.pkg_id = pkg_id
        self.app_name = name
        self.category = category
        self.installed = installed

        self.setObjectName("AppCard")
        self.setProperty("selected", "true" if selected else "false")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(96)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 12, 15, 12)
        layout.setSpacing(6)

        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        self.checkbox = QCheckBox(name)
        self.checkbox.setObjectName("AppCheck")
        self.checkbox.setChecked(selected)
        self.checkbox.setCursor(Qt.PointingHandCursor)
        self.checkbox.toggled.connect(self._on_toggled)

        top_row.addWidget(self.checkbox)
        top_row.addStretch()

        self.state_badge = QLabel("Instalada" if installed else category)
        self.state_badge.setObjectName("CardBadge")
        self.state_badge.setProperty("variant", "good" if installed else "neutral")
        self.state_badge.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        top_row.addWidget(self.state_badge)

        desc_lbl = QLabel(description)
        desc_lbl.setObjectName("CardDesc")
        desc_lbl.setWordWrap(True)

        id_lbl = QLabel(f"winget: {pkg_id}")
        id_lbl.setObjectName("PkgIdLabel")

        layout.addLayout(top_row)
        layout.addWidget(desc_lbl)
        layout.addWidget(id_lbl)

    def _on_toggled(self, checked: bool) -> None:
        self.setProperty("selected", "true" if checked else "false")
        _refresh_style(self)
        self.selection_changed.emit(self.pkg_id, checked)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.checkbox.setChecked(not self.checkbox.isChecked())
        super().mousePressEvent(event)

    def set_selected_silent(self, checked: bool) -> None:
        self.checkbox.blockSignals(True)
        self.checkbox.setChecked(checked)
        self.checkbox.blockSignals(False)
        self.setProperty("selected", "true" if checked else "false")
        _refresh_style(self)

    def mark_simulated_or_installed(self, text: str) -> None:
        self.state_badge.setText(text)
        self.state_badge.setProperty("variant", "sim")
        _refresh_style(self.state_badge)