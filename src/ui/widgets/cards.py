from typing import Any, Optional, Callable, List, Dict
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QProgressBar, QHBoxLayout, QPushButton, QComboBox, QCheckBox
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame

class MetricCard(QFrame):
    def __init__(self, title: str, percentage: float, detail: str):
        super().__init__()
        self.setFrameStyle(QFrame.StyledPanel)
        self.setObjectName("MetricCard")

        layout = QVBoxLayout(self)

        title_label = QLabel(title)
        title_label.setStyleSheet("font-weight: bold; font-size: 14px;")

        self.percentage_label = QLabel(f"{percentage}%")
        self.percentage_label.setStyleSheet("font-size: 28px; font-weight: bold; color: #0078D4;")

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(int(percentage))
        self.progress_bar.setFormat(f"{percentage}%")
        self.progress_bar.setStyleSheet("QProgressBar { border: 1px solid #323238; border-radius: 5px; text-align: center; }")

        detail_label = QLabel(detail)
        detail_label.setStyleSheet("color: #aaaaaa; font-size: 12px;")

        layout.addWidget(title_label)
        layout.addWidget(self.percentage_label)
        layout.addWidget(self.progress_bar)
        layout.addWidget(detail_label)

    def update_value(self, percentage: float, detail: str = None):
        val = float(percentage)
        self.percentage_label.setText(f"{val:.1f}%")
        self.progress_bar.setValue(int(val))
        self.progress_bar.setFormat(f"{val:.1f}%")

class StatusCard(QFrame):
    def __init__(self, title: str, value: str, status: str):
        super().__init__()
        self.setFrameStyle(QFrame.StyledPanel)
        self.setObjectName("StatusCard")

        layout = QVBoxLayout(self)

        title_label = QLabel(title)
        title_label.setStyleSheet("font-weight: bold; font-size: 12px;")

        self.value_label = QLabel(value)
        self.value_label.setStyleSheet("font-size: 16px; font-weight: bold;")

        status_label = QLabel(status)
        status_label.setStyleSheet("color: #0078D4; font-size: 10px; font-weight: bold;")

        layout.addWidget(title_label)
        layout.addWidget(self.value_label)
        layout.addWidget(status_label)

class InteractiveCard(QFrame):
    clicked = Signal()
    def __init__(self, title: str, description: str, status_badge: str, control_type: str = "button",
                   control_value: Any = None, control_label: str = "Simular",
                   on_action: Callable = None):
        super().__init__()
        self.setFrameStyle(QFrame.StyledPanel)
        self.setObjectName("InteractiveCard")

        # Custom Style handled by QSS but we set some properties here
        self.setMinimumHeight(100)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(15)

        # Left side
        left_layout = QVBoxLayout()
        title_label = QLabel(title)
        title_label.setStyleSheet("font-weight: bold; font-size: 14px; color: white;")

        desc_label = QLabel(description)
        desc_label.setStyleSheet("color: #aaaaaa; font-size: 12px;")

        badge_label = QLabel(status_badge)
        badge_label.setStyleSheet("background-color: #3a2e14; color: #f5b942; padding: 2px 6px; border-radius: 4px; font-size: 10px;")

        left_layout.addWidget(title_label)
        left_layout.addWidget(desc_label)
        left_layout.addWidget(badge_label)

        # Right side
        right_layout = QVBoxLayout()
        control_widget = None

        if control_type == "button":
            btn = QPushButton(control_label)
            btn.setMinimumHeight(35)
            btn.clicked.connect(lambda _=None: (self.clicked.emit(), on_action() if on_action else None))
            control_widget = btn
        elif control_type == "switch":
            cb = QCheckBox()
            cb.setChecked(True if control_value else False)
            cb.setCheckable(True)
            # Style this as a pill switch in QSS
            cb.clicked.connect(lambda _=None: (self.clicked.emit(), on_action() if on_action else None))
            control_widget = cb
        elif control_type == "combo":
            combo = QComboBox()
            combo.addItems([control_label] + list(control_value))
            btn = QPushButton("Aplicar")
            btn.setMinimumHeight(35)
            btn.clicked.connect(lambda _=None: (self.clicked.emit(), on_action() if on_action else None))

            hbox = QHBoxLayout()
            hbox.addWidget(combo)
            hbox.addWidget(btn)
            right_layout.addLayout(hbox)
            control_widget = None # handled by hbox
        else:
            right_layout.addWidget(QLabel(description))
            control_widget = None

        if control_widget:
            right_layout.addWidget(control_widget)

        layout.addLayout(left_layout)
        layout.addLayout(right_layout)

from typing import Callable
