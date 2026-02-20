"""
AES-128-GCM uygulama seviyesi sifreleme modulu.

ESP32 tarafindaki crypto_utils.c ile birebir uyumludur.
Ayni passphrase → ayni AES anahtari → karsilikli sifreleme/cozme.

Sifreli mesaj formati (binary):
    [12 byte IV/nonce][N byte ciphertext][16 byte GCM auth tag]
"""

import hashlib
import os
import struct

from Crypto.Cipher import AES

IV_SIZE = 12
TAG_SIZE = 16
OVERHEAD = IV_SIZE + TAG_SIZE


def derive_key(passphrase: str) -> bytes:
    """SHA-256(passphrase) ilk 16 byte → AES-128 anahtari."""
    h = hashlib.sha256(passphrase.encode("utf-8")).digest()
    return h[:16]


class PayloadCrypto:
    """AES-128-GCM encrypt/decrypt. Passphrase bossa sifreleme devre disi."""

    def __init__(self, passphrase: str = ""):
        self._key: bytes | None = None
        if passphrase:
            self._key = derive_key(passphrase)

    @property
    def enabled(self) -> bool:
        return self._key is not None

    def encrypt(self, plaintext: bytes) -> bytes:
        """Sifrele → [IV][ciphertext][tag]"""
        if self._key is None:
            raise RuntimeError("Sifreleme aktif degil (anahtar yok).")

        iv = os.urandom(IV_SIZE)
        cipher = AES.new(self._key, AES.MODE_GCM, nonce=iv)
        ciphertext, tag = cipher.encrypt_and_digest(plaintext)
        return iv + ciphertext + tag

    def decrypt(self, data: bytes) -> bytes:
        """[IV][ciphertext][tag] → plaintext. Tag hatali ise ValueError."""
        if self._key is None:
            raise RuntimeError("Sifreleme aktif degil (anahtar yok).")

        if len(data) <= OVERHEAD:
            raise ValueError(f"Sifreli veri cok kisa ({len(data)} byte).")

        iv = data[:IV_SIZE]
        tag = data[-TAG_SIZE:]
        ciphertext = data[IV_SIZE:-TAG_SIZE]

        cipher = AES.new(self._key, AES.MODE_GCM, nonce=iv)
        return cipher.decrypt_and_verify(ciphertext, tag)
