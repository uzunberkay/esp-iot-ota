import json
import threading
import time

import paho.mqtt.client as mqtt
from PyQt5.QtCore import QObject, pyqtSignal

from crypto_utils import PayloadCrypto
from ota_protocol import (
    ACK_TIMEOUT_SEC,
    CMD_ABORT,
    CMD_REBOOT,
    CMD_VERIFY,
    MAX_RETRIES,
    TOPIC_CHUNK,
    TOPIC_COMMAND,
    TOPIC_INFO,
    TOPIC_STATUS,
    FirmwareInfo,
    format_topic,
    read_chunk_with_crc,
)


class MqttOtaClient(QObject):
    connected = pyqtSignal()
    disconnected = pyqtSignal()
    log_message = pyqtSignal(str)
    device_status = pyqtSignal(str)
    ota_progress = pyqtSignal(int, int)
    ota_finished = pyqtSignal(bool, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._client: mqtt.Client | None = None
        self._device_id: str = ""
        self._firmware: FirmwareInfo | None = None
        self._ota_running = False
        self._ota_thread: threading.Thread | None = None
        self._ack_event = threading.Event()
        self._ack_chunk_index = -1
        self._last_status = ""
        self._stop_flag = False
        self._crypto = PayloadCrypto()

    @property
    def is_connected(self) -> bool:
        return self._client is not None and self._client.is_connected()

    def set_encryption_key(self, key: str):
        self._crypto = PayloadCrypto(key)
        if self._crypto.enabled:
            self.log_message.emit("AES-128-GCM şifreleme aktif.")
        else:
            self.log_message.emit("Şifreleme devre dışı (anahtar boş).")

    def _encrypt_payload(self, data: bytes) -> bytes:
        if self._crypto.enabled:
            return self._crypto.encrypt(data)
        return data

    def _decrypt_payload(self, data: bytes) -> bytes:
        if self._crypto.enabled:
            return self._crypto.decrypt(data)
        return data

    def connect_broker(
        self,
        host: str,
        port: int,
        username: str = "",
        password: str = "",
        tls: bool = False,
        ca_cert_path: str = "",
    ):
        if self._client is not None:
            try:
                self._client.disconnect()
            except Exception:
                pass

        self._client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

        if username:
            self._client.username_pw_set(username, password)

        if tls:
            import ssl
            if ca_cert_path:
                self._client.tls_set(ca_certs=ca_cert_path, tls_version=ssl.PROTOCOL_TLSv1_2)
            else:
                self._client.tls_set(tls_version=ssl.PROTOCOL_TLSv1_2)
            self.log_message.emit("TLS etkinleştirildi.")

        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message

        self.log_message.emit(f"Bağlanılıyor: {host}:{port} {'(TLS)' if tls else '(plaintext)'}")
        try:
            self._client.connect(host, port, keepalive=60)
            self._client.loop_start()
        except Exception as e:
            self.log_message.emit(f"Bağlantı hatası: {e}")

    def disconnect_broker(self):
        if self._client is not None:
            self.abort_ota()
            self._client.loop_stop()
            self._client.disconnect()
            self._client = None

    def set_device_id(self, device_id: str):
        if self._device_id and self.is_connected:
            old_status = format_topic(TOPIC_STATUS, self._device_id)
            self._client.unsubscribe(old_status)

        self._device_id = device_id

        if self.is_connected and device_id:
            self._subscribe_device()

    def start_ota(self, firmware: FirmwareInfo):
        if not self.is_connected:
            self.log_message.emit("MQTT broker'a bağlı değil!")
            return
        if not self._device_id:
            self.log_message.emit("Cihaz ID belirtilmedi!")
            return
        if self._ota_running:
            self.log_message.emit("OTA zaten devam ediyor.")
            return

        self._firmware = firmware
        self._stop_flag = False
        self._ota_running = True
        self._ota_thread = threading.Thread(target=self._ota_worker, daemon=True)
        self._ota_thread.start()

    def abort_ota(self):
        if self._ota_running:
            self._stop_flag = True
            self._ack_event.set()
            if self.is_connected and self._device_id:
                topic = format_topic(TOPIC_COMMAND, self._device_id)
                abort_payload = self._encrypt_payload(CMD_ABORT.encode("utf-8"))
                self._client.publish(topic, abort_payload, qos=1)
            self.log_message.emit("OTA iptal edildi.")

    # ── MQTT Callbacks ──────────────────────────────────────

    def _on_connect(self, client, userdata, flags, rc, properties=None):
        if rc == 0:
            self.log_message.emit("MQTT broker'a bağlandı.")
            self.connected.emit()
            if self._device_id:
                self._subscribe_device()
        else:
            self.log_message.emit(f"Bağlantı başarısız, kod: {rc}")

    def _on_disconnect(self, client, userdata, flags, rc, properties=None):
        self.log_message.emit("MQTT bağlantısı kesildi.")
        self.disconnected.emit()

    def _on_message(self, client, userdata, msg: mqtt.MQTTMessage):
        topic = msg.topic
        raw = msg.payload

        try:
            raw = self._decrypt_payload(raw)
        except Exception:
            pass

        try:
            payload = raw.decode("utf-8")
        except UnicodeDecodeError:
            payload = raw.hex()

        self.log_message.emit(f"← [{topic}] {payload}")

        if topic.endswith("/ota/status"):
            self._handle_status(payload)

    # ── Internal ────────────────────────────────────────────

    def _subscribe_device(self):
        status_topic = format_topic(TOPIC_STATUS, self._device_id)
        self._client.subscribe(status_topic, qos=1)
        self.log_message.emit(f"Dinleniyor: {status_topic}")

    def _handle_status(self, payload: str):
        self._last_status = payload

        try:
            data = json.loads(payload)
            status = data.get("status", "")
        except (json.JSONDecodeError, AttributeError):
            status = payload.strip()

        self.device_status.emit(status)

        if status.startswith("ack:"):
            try:
                self._ack_chunk_index = int(status.split(":")[1])
                self._ack_event.set()
            except (IndexError, ValueError):
                pass
        elif status == "ready":
            self._ack_event.set()
        elif status in ("success", "error"):
            self._ack_event.set()

    def _ota_worker(self):
        fw = self._firmware
        if fw is None:
            return

        try:
            info_topic = format_topic(TOPIC_INFO, self._device_id)
            info_payload = json.dumps(fw.to_dict()).encode("utf-8")
            info_payload = self._encrypt_payload(info_payload)
            self.log_message.emit(f"→ Firmware bilgisi gönderiliyor: {fw.file_name} ({fw.file_size} byte, {fw.total_chunks} chunk)")
            self._client.publish(info_topic, info_payload, qos=1)

            self.log_message.emit("ESP'nin 'ready' yanıtı bekleniyor...")
            self._ack_event.clear()
            if not self._ack_event.wait(timeout=ACK_TIMEOUT_SEC * 3):
                self._finish_ota(False, "ESP 'ready' yanıtı vermedi (timeout).")
                return
            if self._stop_flag:
                self._finish_ota(False, "OTA kullanıcı tarafından iptal edildi.")
                return

            for i in range(fw.total_chunks):
                if self._stop_flag:
                    self._finish_ota(False, "OTA kullanıcı tarafından iptal edildi.")
                    return

                chunk_data = read_chunk_with_crc(fw.file_path, i)
                chunk_data = self._encrypt_payload(chunk_data)
                chunk_topic = format_topic(TOPIC_CHUNK, self._device_id, index=i)

                sent = False
                for attempt in range(MAX_RETRIES):
                    self._ack_event.clear()
                    self._ack_chunk_index = -1
                    self._client.publish(chunk_topic, chunk_data, qos=1)
                    self.log_message.emit(f"→ Chunk {i + 1}/{fw.total_chunks} gönderildi ({len(chunk_data)} byte)")

                    if self._ack_event.wait(timeout=ACK_TIMEOUT_SEC):
                        if self._ack_chunk_index == i:
                            sent = True
                            break
                    if self._stop_flag:
                        self._finish_ota(False, "OTA kullanıcı tarafından iptal edildi.")
                        return
                    self.log_message.emit(f"⚠ Chunk {i + 1} ACK alınamadı, tekrar deneniyor ({attempt + 2}/{MAX_RETRIES})...")

                if not sent:
                    self._finish_ota(False, f"Chunk {i + 1} gönderilemedi ({MAX_RETRIES} deneme başarısız).")
                    return

                self.ota_progress.emit(i + 1, fw.total_chunks)
                time.sleep(0.05)

            cmd_topic = format_topic(TOPIC_COMMAND, self._device_id)
            self._ack_event.clear()
            verify_payload = self._encrypt_payload(CMD_VERIFY.encode("utf-8"))
            self._client.publish(cmd_topic, verify_payload, qos=1)
            self.log_message.emit("→ 'verify' komutu gönderildi, doğrulama bekleniyor...")

            if not self._ack_event.wait(timeout=ACK_TIMEOUT_SEC * 5):
                self._finish_ota(False, "Doğrulama yanıtı alınamadı (timeout).")
                return

            if "success" in self._last_status:
                reboot_payload = self._encrypt_payload(CMD_REBOOT.encode("utf-8"))
                self._client.publish(cmd_topic, reboot_payload, qos=1)
                self.log_message.emit("→ 'reboot' komutu gönderildi.")
                self._finish_ota(True, "OTA güncelleme başarılı! Cihaz yeniden başlatılıyor.")
            else:
                self._finish_ota(False, f"Doğrulama başarısız: {self._last_status}")

        except Exception as e:
            self._finish_ota(False, f"OTA hatası: {e}")

    def _finish_ota(self, success: bool, message: str):
        self._ota_running = False
        self.log_message.emit(message)
        self.ota_finished.emit(success, message)
