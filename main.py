import sys

from PyQt5.QtWidgets import QApplication

from mqtt_ota_client import MqttOtaClient
from ota_protocol import prepare_firmware
from ui_main_window import DARK_STYLE, MainWindow


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(DARK_STYLE)

    window = MainWindow()
    client = MqttOtaClient()

    # ── Broker bağlantı butonları ────────────────────────────

    def on_connect_clicked():
        host = window.input_host.text().strip()
        port = window.input_port.value()
        user = window.input_user.text().strip()
        pwd = window.input_pass.text().strip()
        if not host:
            window.append_log("Host adresi boş olamaz.")
            return
        device_id = window.input_device_id.text().strip()
        client.set_device_id(device_id)

        use_tls = window.chk_tls.isChecked()
        ca_path = window.input_ca_cert.text().strip()
        client.connect_broker(host, port, user, pwd, tls=use_tls, ca_cert_path=ca_path)

    def on_disconnect_clicked():
        client.disconnect_broker()

    window.btn_connect.clicked.connect(on_connect_clicked)
    window.btn_disconnect.clicked.connect(on_disconnect_clicked)

    # ── Device ID değişikliği ──────────────────────────────────

    def on_device_id_changed():
        device_id = window.input_device_id.text().strip()
        client.set_device_id(device_id)

    window.input_device_id.editingFinished.connect(on_device_id_changed)

    # ── MQTT client sinyalleri → UI ─────────────────────────

    client.connected.connect(lambda: window.set_broker_connected(True))
    client.disconnected.connect(lambda: window.set_broker_connected(False))
    client.log_message.connect(window.append_log)
    client.ota_progress.connect(window.update_progress)
    client.ota_finished.connect(window.show_ota_result)

    client.device_status.connect(
        lambda s: window.lbl_device_status.setText(f"Son durum: {s}")
    )

    # ── OTA başlat / iptal ───────────────────────────────────

    def on_start_ota():
        file_path = window.input_file.text().strip()
        if not file_path:
            window.append_log("Firmware dosyası seçilmedi!")
            return

        encryption_key = window.input_encryption_key.text().strip()
        client.set_encryption_key(encryption_key)

        signing_key = window.input_signing_key.text().strip()
        firmware = prepare_firmware(file_path, signing_key=signing_key)

        sign_info = ""
        if firmware.signature:
            sign_info = f"\n  İmza:   {firmware.signature[:32]}..."
        window.append_log(
            f"Firmware hazırlandı: {firmware.file_name} | "
            f"{firmware.file_size:,} byte | {firmware.total_chunks} chunk\n"
            f"  MD5:    {firmware.md5_hash}\n"
            f"  SHA256: {firmware.sha256_hash}{sign_info}"
        )
        window.progress_bar.setValue(0)
        window.progress_bar.setMaximum(firmware.total_chunks)
        window.set_ota_running(True)
        client.start_ota(firmware)

    def on_abort_ota():
        client.abort_ota()
        window.set_ota_running(False)

    window.btn_start_ota.clicked.connect(on_start_ota)
    window.btn_abort_ota.clicked.connect(on_abort_ota)

    # ── Uygulama kapatılınca temizlik ────────────────────────

    def on_close():
        client.disconnect_broker()

    app.aboutToQuit.connect(on_close)

    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
