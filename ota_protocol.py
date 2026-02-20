import binascii
import hashlib
import hmac
import math
import os
import struct
from dataclasses import dataclass, field

CHUNK_SIZE = 4096  # 4 KB
MAX_RETRIES = 3
ACK_TIMEOUT_SEC = 5
RECONNECT_DELAY_SEC = 3

TOPIC_INFO = "{device_id}/ota/info"
TOPIC_CHUNK = "{device_id}/ota/chunk/{index}"
TOPIC_COMMAND = "{device_id}/ota/command"
TOPIC_STATUS = "{device_id}/ota/status"

CMD_START = "start"
CMD_VERIFY = "verify"
CMD_REBOOT = "reboot"
CMD_ABORT = "abort"


@dataclass
class FirmwareInfo:
    file_path: str
    file_name: str
    file_size: int
    md5_hash: str
    sha256_hash: str
    total_chunks: int
    signature: str = ""

    def to_dict(self) -> dict:
        d = {
            "file_name": self.file_name,
            "file_size": self.file_size,
            "md5": self.md5_hash,
            "sha256": self.sha256_hash,
            "total_chunks": self.total_chunks,
            "chunk_size": CHUNK_SIZE,
        }
        if self.signature:
            d["signature"] = self.signature
        return d


def compute_md5(file_path: str) -> str:
    h = hashlib.md5()
    with open(file_path, "rb") as f:
        while True:
            block = f.read(8192)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def compute_sha256(file_path: str) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            block = f.read(8192)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def compute_hmac_signature(sha256_hex: str, signing_key: str) -> str:
    """HMAC-SHA256(key, sha256_hex) — firmware imzasi."""
    return hmac.new(
        signing_key.encode("utf-8"),
        sha256_hex.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def compute_key_proof(signing_key: str) -> str:
    """HMAC-SHA256(key, OTA_KEY_CHECK_STRING) — basinda key eslesmesi icin."""
    return hmac.new(
        signing_key.encode("utf-8"),
        OTA_KEY_CHECK_STRING.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def prepare_firmware(file_path: str, signing_key: str = "") -> FirmwareInfo:
    file_size = os.path.getsize(file_path)
    md5_hash = compute_md5(file_path)
    sha256_hash = compute_sha256(file_path)
    total_chunks = math.ceil(file_size / CHUNK_SIZE)
    file_name = os.path.basename(file_path)

    signature = ""
    key_proof = ""
    if signing_key:
        signature = compute_hmac_signature(sha256_hash, signing_key)
        key_proof = compute_key_proof(signing_key)

    return FirmwareInfo(
        file_path=file_path,
        file_name=file_name,
        file_size=file_size,
        md5_hash=md5_hash,
        sha256_hash=sha256_hash,
        total_chunks=total_chunks,
        signature=signature,
        key_proof=key_proof,
    )


def read_chunk(file_path: str, chunk_index: int) -> bytes:
    """Ham chunk verisi (geriye donuk uyumluluk icin)."""
    offset = chunk_index * CHUNK_SIZE
    with open(file_path, "rb") as f:
        f.seek(offset)
        return f.read(CHUNK_SIZE)


def read_chunk_with_crc(file_path: str, chunk_index: int) -> bytes:
    """CRC32 header'li chunk: [4B CRC32 LE][data]."""
    data = read_chunk(file_path, chunk_index)
    crc = binascii.crc32(data) & 0xFFFFFFFF
    return struct.pack("<I", crc) + data


def format_topic(template: str, device_id: str, **kwargs) -> str:
    return template.format(device_id=device_id, **kwargs)
