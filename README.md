# esp-iot-ota

**esp-iot-template** projesindeki ESP32 cihazlara **MQTT** üzerinden güvenli, kablosuz **OTA (Over-The-Air)** firmware güncellemesi gönderen masaüstü uygulaması. PyQt5 arayüzü ile kullanımı kolaydır.

## Özellikler

- ✅ MQTT broker üzerinden chunk tabanlı firmware transferi (4 KB/chunk)
- ✅ **AES-128-GCM** ile opsiyonel payload şifreleme
- ✅ **HMAC-SHA256** ile opsiyonel firmware imzalama
- ✅ **TLS** desteği (port 8883)
- ✅ **CRC32** ile chunk doğrulama
- ✅ ACK/retry mekanizması (3 deneme, 5 sn timeout)
- ✅ İlerleme çubuğu ve detaylı log paneli
- ✅ Dark theme arayüz

## Gereksinimler

- Python 3.9+
- Mosquitto veya başka bir MQTT broker (lokal ya da uzak)

## Kurulum

```bash
pip install -r requirements.txt
```

## Çalıştırma

```bash
python main.py
```

## Kullanım

1. **Broker Bağlantısı**: Host, port (1883/8883), isteğe bağlı kullanıcı/şifre girerek "Bağlan" butonuna basın.
   - TLS kullanmak için "TLS Kullan" checkbox'ını işaretleyin ve opsiyonel olarak CA sertifikası seçin.
2. **Device ID**: ESP32 cihazınızın MQTT'de kullandığı ID'yi girin (ör: `ESP32:94B5552B3E34`).
3. **Firmware Seçimi**: "Dosya Seç" ile `.bin` firmware dosyasını seçin.
   - **Signing Key** (opsiyonel): HMAC-SHA256 imza anahtarı - firmware'in bütünlüğünü doğrulamak için.
   - **Encryption Key** (opsiyonel): AES-128-GCM şifreleme anahtarı - payload'ları şifrelemek için.
4. **OTA Başlat**: "OTA Başlat" butonuyla güncellemeyi tetikleyin.
5. **İzleme**: İlerleme çubuğu ve log panelinden süreci takip edin.

## MQTT Topic Yapısı

ESP firmware'ının (`esp-iot-template`) aşağıdaki topic'leri dinlemesi ve yanıt vermesi gerekir:

| Topic | Yön | Açıklama |
|-------|-----|----------|
| `{device_id}/ota/info` | PC → ESP | Firmware meta verisi (JSON) |
| `{device_id}/ota/chunk/{index}` | PC → ESP | Binary firmware parçaları (CRC32 header + 4 KB data) |
| `{device_id}/ota/command` | PC → ESP | Komutlar: `verify`, `reboot`, `abort` |
| `{device_id}/ota/status` | ESP → PC | Durum mesajları (JSON veya düz metin) |

### Info Payload Örneği

```json
{
  "file_name": "firmware.bin",
  "file_size": 524288,
  "md5": "d41d8cd98f00b204e9800998ecf8427e",
  "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "total_chunks": 128,
  "chunk_size": 4096,
  "signature": "abc123..." // HMAC-SHA256 imza (opsiyonel)
}
```

### ESP'nin Göndermesi Gereken Status Mesajları

| Durum | Ne Zaman |
|-------|----------|
| `ready` | `info` alındıktan sonra, OTA'ya hazır |
| `ack:N` | N numaralı chunk başarıyla alındı (ör: `ack:0`, `ack:1`) |
| `success` | `verify` sonrası checksum doğruysa |
| `error` | Herhangi bir hata durumunda |

## OTA Akışı

```
PC                    MQTT Broker                 ESP32
 │                         │                         │
 │── info ───────────────→ │ ────────────────────→  │
 │←────────────────────── │ ←────── ready ────────  │
 │── chunk/0..N ────────→ │ ────────────────────→  │
 │←────────────────────── │ ←────── ack:N ───────  │
 │── command: verify ───→ │ ────────────────────→  │
 │←────────────────────── │ ←────── success ─────  │
 │── command: reboot ───→ │ ────────────────────→  │
 │                               │                     (yeniden başlatma)
```

## Protokol Detayları

- **Chunk boyutu**: 4096 byte (4 KB)
- **Chunk format**: `[4B CRC32 LE][data]` - Her chunk CRC32 header ile gönderilir
- **ACK timeout**: 5 saniye
- **Maksimum yeniden deneme**: 3
- **Checksum algoritmaları**: MD5 ve SHA256
- **MQTT QoS**: 1 (en az bir kez teslimat garantisi)
- **Şifreleme**: AES-128-GCM (opsiyonel) - `[12B IV][ciphertext][16B tag]` formatında
- **İmzalama**: HMAC-SHA256 (opsiyonel) - firmware bütünlüğü için

## Standalone EXE (PyInstaller)

Windows için standalone executable oluşturmak için:

```bash
pyinstaller ESP32_OTA_Updater.spec
```

Oluşturulan `.exe` dosyası `dist/` klasöründe bulunur.

## İlgili Projeler

- **[esp-iot-template](https://github.com/your-username/esp-iot-template)** - ESP32 firmware projesi (OTA alıcı tarafı)

## Lisans

[Lisans bilginizi buraya ekleyin]
