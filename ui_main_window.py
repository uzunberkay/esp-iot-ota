import os

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

DARK_STYLE = """
QMainWindow, QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
    font-family: 'Segoe UI', sans-serif;
}
QGroupBox {
    border: 1px solid #45475a;
    border-radius: 8px;
    margin-top: 14px;
    padding: 14px 10px 10px 10px;
    font-weight: bold;
    font-size: 13px;
    color: #89b4fa;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 14px;
    padding: 0 6px;
}
QLabel {
    color: #bac2de;
    font-size: 12px;
}
QLineEdit, QSpinBox {
    background-color: #313244;
    border: 1px solid #45475a;
    border-radius: 6px;
    padding: 6px 10px;
    color: #cdd6f4;
    font-size: 12px;
    selection-background-color: #585b70;
}
QLineEdit:focus, QSpinBox:focus {
    border: 1px solid #89b4fa;
}
QPushButton {
    background-color: #89b4fa;
    color: #1e1e2e;
    border: none;
    border-radius: 6px;
    padding: 8px 18px;
    font-weight: bold;
    font-size: 12px;
    min-height: 20px;
}
QPushButton:hover {
    background-color: #74c7ec;
}
QPushButton:pressed {
    background-color: #585b70;
    color: #cdd6f4;
}
QPushButton:disabled {
    background-color: #45475a;
    color: #6c7086;
}
QPushButton#btnDanger {
    background-color: #f38ba8;
    color: #1e1e2e;
}
QPushButton#btnDanger:hover {
    background-color: #eba0ac;
}
QPushButton#btnSuccess {
    background-color: #a6e3a1;
    color: #1e1e2e;
}
QPushButton#btnSuccess:hover {
    background-color: #94e2d5;
}
QProgressBar {
    background-color: #313244;
    border: 1px solid #45475a;
    border-radius: 6px;
    text-align: center;
    color: #cdd6f4;
    font-size: 12px;
    min-height: 22px;
}
QProgressBar::chunk {
    background-color: #89b4fa;
    border-radius: 5px;
}
QPlainTextEdit {
    background-color: #181825;
    border: 1px solid #45475a;
    border-radius: 6px;
    color: #a6adc8;
    font-family: 'Consolas', 'Courier New', monospace;
    font-size: 11px;
    padding: 6px;
    selection-background-color: #45475a;
}
QLabel#statusOnline {
    color: #a6e3a1;
    font-weight: bold;
}
QLabel#statusOffline {
    color: #f38ba8;
    font-weight: bold;
}
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ESP32 MQTT OTA Updater")
        self.setMinimumSize(720, 680)
        self.resize(780, 750)

        central = QWidget()
        self.setCentralWidget(central)
        root_layout = QVBoxLayout(central)
        root_layout.setSpacing(10)
        root_layout.setContentsMargins(16, 16, 16, 16)

        # Title
        title = QLabel("ESP32 MQTT OTA Updater")
        title.setFont(QFont("Segoe UI", 18, QFont.Bold))
        title.setStyleSheet("color: #89b4fa; margin-bottom: 2px;")
        title.setAlignment(Qt.AlignCenter)
        root_layout.addWidget(title)

        # ── Broker Connection ───────────────────────────────
        broker_group = QGroupBox("MQTT Broker Bağlantısı")
        broker_layout = QVBoxLayout(broker_group)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("Host:"))
        self.input_host = QLineEdit("localhost")
        self.input_host.setPlaceholderText("ör: 192.168.1.100")
        row1.addWidget(self.input_host, 3)
        row1.addWidget(QLabel("Port:"))
        self.input_port = QSpinBox()
        self.input_port.setRange(1, 65535)
        self.input_port.setValue(1883)
        row1.addWidget(self.input_port, 1)
        broker_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("Kullanıcı:"))
        self.input_user = QLineEdit()
        self.input_user.setPlaceholderText("(opsiyonel)")
        row2.addWidget(self.input_user, 2)
        row2.addWidget(QLabel("Şifre:"))
        self.input_pass = QLineEdit()
        self.input_pass.setEchoMode(QLineEdit.Password)
        self.input_pass.setPlaceholderText("(opsiyonel)")
        row2.addWidget(self.input_pass, 2)
        broker_layout.addLayout(row2)

        row_tls = QHBoxLayout()
        self.chk_tls = QCheckBox("TLS Kullan")
        self.chk_tls.setStyleSheet("color: #cdd6f4; font-size: 12px;")
        row_tls.addWidget(self.chk_tls)
        self.input_ca_cert = QLineEdit()
        self.input_ca_cert.setReadOnly(True)
        self.input_ca_cert.setPlaceholderText("CA sertifikası (ca.crt) — opsiyonel")
        row_tls.addWidget(self.input_ca_cert, 3)
        self.btn_browse_ca = QPushButton("CA Seç")
        self.btn_browse_ca.setEnabled(False)
        row_tls.addWidget(self.btn_browse_ca)
        broker_layout.addLayout(row_tls)

        row3 = QHBoxLayout()
        self.btn_connect = QPushButton("Bağlan")
        self.btn_disconnect = QPushButton("Bağlantıyı Kes")
        self.btn_disconnect.setObjectName("btnDanger")
        self.btn_disconnect.setEnabled(False)
        self.lbl_broker_status = QLabel("● Bağlı Değil")
        self.lbl_broker_status.setObjectName("statusOffline")
        row3.addWidget(self.btn_connect)
        row3.addWidget(self.btn_disconnect)
        row3.addStretch()
        row3.addWidget(self.lbl_broker_status)
        broker_layout.addLayout(row3)

        root_layout.addWidget(broker_group)

        # ── Device ──────────────────────────────────────────
        device_group = QGroupBox("Cihaz")
        device_layout = QHBoxLayout(device_group)
        device_layout.addWidget(QLabel("Device ID:"))
        self.input_device_id = QLineEdit("")
        self.input_device_id.setPlaceholderText("ör: ESP32:94B5552B3E34")
        device_layout.addWidget(self.input_device_id, 3)
        self.lbl_device_status = QLabel("")
        device_layout.addWidget(self.lbl_device_status)

        root_layout.addWidget(device_group)

        # ── Firmware ────────────────────────────────────────
        fw_group = QGroupBox("Firmware Dosyası")
        fw_layout = QVBoxLayout(fw_group)

        fw_row = QHBoxLayout()
        self.input_file = QLineEdit()
        self.input_file.setReadOnly(True)
        self.input_file.setPlaceholderText("Bir .bin dosyası seçin...")
        fw_row.addWidget(self.input_file, 4)
        self.btn_browse = QPushButton("Dosya Seç")
        fw_row.addWidget(self.btn_browse)
        fw_layout.addLayout(fw_row)

        self.lbl_file_info = QLabel("")
        self.lbl_file_info.setStyleSheet("color: #6c7086; font-size: 11px;")
        fw_layout.addWidget(self.lbl_file_info)

        fw_sign_row = QHBoxLayout()
        fw_sign_row.addWidget(QLabel("Signing Key:"))
        self.input_signing_key = QLineEdit()
        self.input_signing_key.setPlaceholderText("HMAC-SHA256 imza anahtarı (opsiyonel)")
        self.input_signing_key.setEchoMode(QLineEdit.Password)
        fw_sign_row.addWidget(self.input_signing_key, 3)
        fw_layout.addLayout(fw_sign_row)

        fw_enc_row = QHBoxLayout()
        fw_enc_row.addWidget(QLabel("Encryption Key:"))
        self.input_encryption_key = QLineEdit()
        self.input_encryption_key.setPlaceholderText("AES-128-GCM şifreleme anahtarı (opsiyonel)")
        self.input_encryption_key.setEchoMode(QLineEdit.Password)
        fw_enc_row.addWidget(self.input_encryption_key, 3)
        fw_layout.addLayout(fw_enc_row)

        root_layout.addWidget(fw_group)

        # ── OTA Control ────────────────────────────────────
        ota_group = QGroupBox("OTA Güncelleme")
        ota_layout = QVBoxLayout(ota_group)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("%v / %m chunk (%p%)")
        ota_layout.addWidget(self.progress_bar)

        ota_btn_row = QHBoxLayout()
        self.btn_start_ota = QPushButton("OTA Başlat")
        self.btn_start_ota.setObjectName("btnSuccess")
        self.btn_start_ota.setEnabled(False)
        self.btn_abort_ota = QPushButton("İptal")
        self.btn_abort_ota.setObjectName("btnDanger")
        self.btn_abort_ota.setEnabled(False)
        self.lbl_ota_status = QLabel("")
        ota_btn_row.addWidget(self.btn_start_ota)
        ota_btn_row.addWidget(self.btn_abort_ota)
        ota_btn_row.addStretch()
        ota_btn_row.addWidget(self.lbl_ota_status)
        ota_layout.addLayout(ota_btn_row)

        root_layout.addWidget(ota_group)

        # ── Log ─────────────────────────────────────────────
        log_group = QGroupBox("Log")
        log_layout = QVBoxLayout(log_group)
        self.log_text = QPlainTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumBlockCount(500)
        log_layout.addWidget(self.log_text)

        log_btn_row = QHBoxLayout()
        self.btn_clear_log = QPushButton("Temizle")
        self.btn_clear_log.setStyleSheet(
            "background-color: #45475a; color: #cdd6f4; padding: 5px 14px;"
        )
        log_btn_row.addStretch()
        log_btn_row.addWidget(self.btn_clear_log)
        log_layout.addLayout(log_btn_row)

        root_layout.addWidget(log_group, 1)

        # ── Signals (internal UI only) ──────────────────────
        self.btn_clear_log.clicked.connect(self.log_text.clear)
        self.btn_browse.clicked.connect(self._browse_file)
        self.btn_browse_ca.clicked.connect(self._browse_ca_cert)
        self.chk_tls.toggled.connect(self._on_tls_toggled)

    # ── UI Helpers ──────────────────────────────────────────

    def _on_tls_toggled(self, checked: bool):
        self.btn_browse_ca.setEnabled(checked)
        if checked:
            self.input_port.setValue(8883)
        else:
            self.input_port.setValue(1883)
            self.input_ca_cert.clear()

    def _browse_ca_cert(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "CA Sertifikası Seç",
            "",
            "Certificate Files (*.crt *.pem *.cer);;All Files (*)",
        )
        if path:
            self.input_ca_cert.setText(path)

    def _browse_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Firmware Dosyası Seç",
            "",
            "Binary Files (*.bin);;All Files (*)",
        )
        if path:
            self.input_file.setText(path)
            size = os.path.getsize(path)
            self.lbl_file_info.setText(
                f"Boyut: {size:,} byte  ({size / 1024:.1f} KB)"
            )
            self.btn_start_ota.setEnabled(True)

    def append_log(self, text: str):
        self.log_text.appendPlainText(text)

    def set_broker_connected(self, connected: bool):
        if connected:
            self.lbl_broker_status.setText("● Bağlı")
            self.lbl_broker_status.setObjectName("statusOnline")
            self.btn_connect.setEnabled(False)
            self.btn_disconnect.setEnabled(True)
        else:
            self.lbl_broker_status.setText("● Bağlı Değil")
            self.lbl_broker_status.setObjectName("statusOffline")
            self.btn_connect.setEnabled(True)
            self.btn_disconnect.setEnabled(False)
        self.lbl_broker_status.style().unpolish(self.lbl_broker_status)
        self.lbl_broker_status.style().polish(self.lbl_broker_status)

    def set_ota_running(self, running: bool):
        self.btn_start_ota.setEnabled(not running)
        self.btn_abort_ota.setEnabled(running)
        self.btn_browse.setEnabled(not running)
        self.input_device_id.setEnabled(not running)
        if running:
            self.lbl_ota_status.setText("Güncelleme devam ediyor...")
            self.lbl_ota_status.setStyleSheet("color: #f9e2af; font-weight: bold;")
        else:
            self.lbl_ota_status.setText("")

    def update_progress(self, current: int, total: int):
        self.progress_bar.setMaximum(total)
        self.progress_bar.setValue(current)

    def show_ota_result(self, success: bool, message: str):
        self.set_ota_running(False)
        if success:
            self.lbl_ota_status.setText("Başarılı!")
            self.lbl_ota_status.setStyleSheet("color: #a6e3a1; font-weight: bold;")
            QMessageBox.information(self, "OTA Başarılı", message)
        else:
            self.lbl_ota_status.setText("Başarısız")
            self.lbl_ota_status.setStyleSheet("color: #f38ba8; font-weight: bold;")
            QMessageBox.warning(self, "OTA Hatası", message)
