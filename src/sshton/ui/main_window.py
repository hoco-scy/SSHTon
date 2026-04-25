from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QStyle,
    QSystemTrayIcon,
    QWidget,
)
from qasync import asyncSlot

from sshton.config_store import ConfigStore
from sshton.models import AppConfig, AuthMode, TunnelProfile
from sshton.security import load_password, save_password
from sshton.sidecar.gotun_engine import GotunEngine


class MainWindow(QMainWindow):
    def __init__(self, config_store: ConfigStore) -> None:
        super().__init__()
        self.setWindowTitle("SSHTon")
        self.resize(900, 620)

        self._config_store = config_store
        self._config = self._config_store.load()
        self._engine = GotunEngine(log_callback=self._append_log)
        self._allow_close = False

        self._profile_name = QLineEdit()
        self._host = QLineEdit()
        self._ssh_port = QSpinBox()
        self._username = QLineEdit()
        self._auth_mode = QComboBox()
        self._password = QLineEdit()
        self._key_path = QLineEdit()
        self._local_bind_host = QLineEdit()
        self._local_bind_port = QSpinBox()
        self._remote_host = QLineEdit()
        self._remote_port = QSpinBox()
        self._auto_reconnect = QCheckBox("自动重连")
        self._status = QLabel("未连接")
        self._logs = QPlainTextEdit()

        self._connect_button = QPushButton("连接")
        self._disconnect_button = QPushButton("断开")
        self._save_button = QPushButton("保存配置")

        self._setup_widgets()
        self._setup_layout()
        self._setup_tray()
        self._load_profile_to_form(self._config.get_selected_profile())

    def _setup_widgets(self) -> None:
        self._ssh_port.setRange(1, 65535)
        self._local_bind_port.setRange(1, 65535)
        self._remote_port.setRange(1, 65535)

        self._auth_mode.addItems([AuthMode.PASSWORD.value, AuthMode.KEY.value])
        self._password.setEchoMode(QLineEdit.EchoMode.Password)

        self._logs.setReadOnly(True)
        self._status.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self._connect_button.clicked.connect(self._on_connect_clicked)
        self._disconnect_button.clicked.connect(self._on_disconnect_clicked)
        self._save_button.clicked.connect(self._on_save_clicked)

    def _setup_layout(self) -> None:
        root = QWidget()
        grid = QGridLayout(root)

        form_group = QGroupBox("隧道配置")
        form = QFormLayout(form_group)

        form.addRow("配置名称", self._profile_name)
        form.addRow("SSH 主机", self._host)
        form.addRow("SSH 端口", self._ssh_port)
        form.addRow("用户名", self._username)
        form.addRow("认证方式", self._auth_mode)
        form.addRow("密码（keyring 存储）", self._password)
        form.addRow("私钥路径", self._key_path)
        form.addRow("本地监听地址", self._local_bind_host)
        form.addRow("本地监听端口", self._local_bind_port)
        form.addRow("远端目标地址", self._remote_host)
        form.addRow("远端目标端口", self._remote_port)
        form.addRow("连接策略", self._auto_reconnect)

        button_row = QHBoxLayout()
        button_row.addWidget(self._save_button)
        button_row.addWidget(self._connect_button)
        button_row.addWidget(self._disconnect_button)

        status_group = QGroupBox("状态")
        status_layout = QHBoxLayout(status_group)
        status_layout.addWidget(QLabel("当前状态："))
        status_layout.addWidget(self._status)
        status_layout.addStretch(1)

        log_group = QGroupBox("日志")
        log_layout = QHBoxLayout(log_group)
        log_layout.addWidget(self._logs)

        grid.addWidget(form_group, 0, 0)
        grid.addLayout(button_row, 1, 0)
        grid.addWidget(status_group, 2, 0)
        grid.addWidget(log_group, 3, 0)
        grid.setRowStretch(3, 1)

        self.setCentralWidget(root)

    def _setup_tray(self) -> None:
        self._tray = QSystemTrayIcon(self)
        self._tray.setToolTip("SSHTon")
        icon = self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
        self._tray.setIcon(icon if not icon.isNull() else QIcon())

        show_action = QAction("显示主界面", self)
        connect_action = QAction("连接", self)
        disconnect_action = QAction("断开", self)
        quit_action = QAction("退出", self)

        show_action.triggered.connect(self.showNormal)
        connect_action.triggered.connect(self._on_connect_clicked)
        disconnect_action.triggered.connect(self._on_disconnect_clicked)
        quit_action.triggered.connect(self._on_quit_clicked)

        menu = QMenu()
        menu.addAction(show_action)
        menu.addAction(connect_action)
        menu.addAction(disconnect_action)
        menu.addSeparator()
        menu.addAction(quit_action)

        self._tray.setContextMenu(menu)
        self._tray.show()

    def _append_log(self, message: str) -> None:
        now = datetime.now().strftime("%H:%M:%S")
        self._logs.appendPlainText(f"[{now}] {message}")

    def _load_profile_to_form(self, profile: TunnelProfile) -> None:
        self._profile_name.setText(profile.name)
        self._host.setText(profile.host)
        self._ssh_port.setValue(profile.ssh_port)
        self._username.setText(profile.username)
        self._auth_mode.setCurrentText(profile.auth_mode.value)
        self._key_path.setText(profile.key_path or "")
        self._local_bind_host.setText(profile.local_bind_host)
        self._local_bind_port.setValue(profile.local_bind_port)
        self._remote_host.setText(profile.remote_host)
        self._remote_port.setValue(profile.remote_port)
        self._auto_reconnect.setChecked(profile.auto_reconnect)

        saved = load_password(profile.name, profile.username)
        self._password.setText(saved or "")

    def _build_profile_from_form(self) -> TunnelProfile:
        auth_mode = AuthMode(self._auth_mode.currentText())
        return TunnelProfile(
            name=self._profile_name.text().strip() or "default",
            host=self._host.text().strip() or "127.0.0.1",
            ssh_port=self._ssh_port.value(),
            username=self._username.text().strip() or "root",
            auth_mode=auth_mode,
            key_path=self._key_path.text().strip() or None,
            local_bind_host=self._local_bind_host.text().strip() or "127.0.0.1",
            local_bind_port=self._local_bind_port.value(),
            remote_host=self._remote_host.text().strip() or "127.0.0.1",
            remote_port=self._remote_port.value(),
            auto_reconnect=self._auto_reconnect.isChecked(),
        )

    def _persist_current_profile(self) -> TunnelProfile:
        profile = self._build_profile_from_form()
        password = self._password.text()
        if profile.auth_mode == AuthMode.PASSWORD and password:
            save_password(profile.name, profile.username, password)

        self._config = AppConfig(selected_profile=profile.name, profiles=[profile])
        self._config_store.save(self._config)
        return profile

    def _set_status(self, value: str) -> None:
        self._status.setText(value)

    @asyncSlot()
    async def _on_connect_clicked(self) -> None:
        try:
            profile = self._persist_current_profile()
            password = None
            if profile.auth_mode == AuthMode.PASSWORD:
                password = load_password(profile.name, profile.username)
                if not password:
                    raise ValueError("密码模式下未找到凭据，请先输入密码并保存")

            await self._engine.start(profile, password=password)
            self._set_status("已连接")
        except Exception as exc:  # noqa: BLE001
            self._append_log(f"[error] {exc}")
            self._set_status("连接失败")
            QMessageBox.critical(self, "连接失败", str(exc))

    @asyncSlot()
    async def _on_disconnect_clicked(self) -> None:
        await self._engine.stop()
        self._set_status("已断开")

    def _on_save_clicked(self) -> None:
        try:
            self._persist_current_profile()
            QMessageBox.information(self, "保存成功", "配置已保存")
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "保存失败", str(exc))

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._allow_close:
            super().closeEvent(event)
            return

        event.ignore()
        self.hide()
        self._tray.showMessage("SSHTon", "程序已最小化到托盘")

    @asyncSlot()
    async def _on_quit_clicked(self) -> None:
        await self._engine.stop()
        self._tray.hide()
        self._allow_close = True
        self.close()
