# ESP32 MQTT OTA Updater

ESP32 cihazlara MQTT üzerinden OTA (Over-The-Air) firmware güncellemesi gönderen masaüstü uygulama.

## Kurulum

```bash
pip install -r requirements.txt
```

Gereksinimler:
- Python 3.9+
- Mosquitto veya başka bir MQTT broker (lokal ya da uzak)

## Çalıştırma

```bash
python main.py
```

## Kullanım

1. **Broker Bağlantısı**: Host ve port bilgilerini girin, "Bağlan" butonuna basın.
2. **Device ID**: ESP cihazınızın kullandığı ID'yi girin (varsayılan: `esp32_01`).
3. **Firmware Seçimi**: "Dosya Seç" ile `.bin` firmware dosyasını seçin.
4. **OTA Başlat**: "OTA Başlat" butonuyla güncellemeyi tetikleyin.
5. **İzleme**: İlerleme çubuğu ve log panelinden süreci takip edin.

## MQTT Topic Yapısı

ESP firmware'ının aşağıdaki topic'leri dinlemesi ve yanıt vermesi gerekir:

| Topic | Yön | Açıklama |
|---|---|---|
| `ota/{device_id}/info` | PC → ESP | Firmware meta verisi (JSON) |
| `ota/{device_id}/chunk/{index}` | PC → ESP | Binary firmware parçaları (4 KB) |
| `ota/{device_id}/command` | PC → ESP | Komutlar: `start`, `verify`, `reboot`, `abort` |
| `ota/{device_id}/status` | ESP → PC | Durum mesajları (JSON veya düz metin) |

### Info Payload Örneği

```json
{
  "file_name": "firmware.bin",
  "file_size": 524288,
  "md5": "d41d8cd98f00b204e9800998ecf8427e",
  "total_chunks": 128,
  "chunk_size": 4096
}
```

### ESP'nin Göndermesi Gereken Status Mesajları

| Durum | Ne Zaman |
|---|---|
| `ready` | `info` alındıktan sonra, OTA'ya hazır |
| `ack:N` | N numaralı chunk başarıyla alındı (ör: `ack:0`, `ack:1`) |
| `success` | `verify` sonrası checksum doğruysa |
| `error` | Herhangi bir hata durumunda |

## OTA Akışı

```
PC                          MQTT Broker                    ESP32
 │                               │                           │
 │── info (JSON) ──────────────→ │ ────────────────────────→ │
 │                               │ ←──────────── ready ───── │
 │← ready ─────────────────────  │                           │
 │                               │                           │
 │── chunk/0 (binary) ────────→ │ ────────────────────────→ │
 │                               │ ←──────────── ack:0 ───── │
 │← ack:0 ─────────────────────  │                           │
 │      ... (tekrar) ...         │                           │
 │                               │                           │
 │── command: verify ──────────→ │ ────────────────────────→ │
 │                               │ ←──────────── success ─── │
 │← success ───────────────────  │                           │
 │── command: reboot ──────────→ │ ────────────────────────→ │
 │                               │                     (yeniden başlatma)
```

## Protokol Detayları

- Chunk boyutu: 4096 byte (4 KB)
- Her chunk için ACK bekleme süresi: 5 saniye
- Maksimum yeniden deneme: 3
- Checksum algoritması: MD5
- MQTT QoS: 1
