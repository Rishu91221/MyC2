import logging
from typing import Optional
from config import Config

logger = logging.getLogger("C2-KMS")


class KMSBackend:
    def wrap(self, dek: bytes, context: bytes) -> bytes:
        raise NotImplementedError

    def unwrap(self, wrapped: bytes, context: bytes) -> bytes:
        raise NotImplementedError


class LocalKEKBackend(KMSBackend):
    def __init__(self, kek: bytes):
        from cryptography.hazmat.primitives.keywrap import aes_key_wrap, aes_key_unwrap
        self._kek = kek
        self._wrap = aes_key_wrap
        self._unwrap = aes_key_unwrap

    def wrap(self, dek: bytes, context: bytes) -> bytes:
        return self._wrap(self._kek, dek)

    def unwrap(self, wrapped: bytes, context: bytes) -> bytes:
        return self._unwrap(self._kek, wrapped)


class AWSKMSBackend(KMSBackend):
    def __init__(self, key_id: str):
        import boto3
        self._client = boto3.client("kms")
        self._key_id = key_id

    def wrap(self, dek: bytes, context: bytes) -> bytes:
        import base64
        resp = self._client.encrypt(
            KeyId=self._key_id, Plaintext=dek,
            EncryptionContext={"ctx": base64.b64encode(context).decode()},
        )
        return resp["CiphertextBlob"]

    def unwrap(self, wrapped: bytes, context: bytes) -> bytes:
        import base64
        resp = self._client.decrypt(
            CiphertextBlob=wrapped,
            EncryptionContext={"ctx": base64.b64encode(context).decode()},
        )
        return resp["Plaintext"]


class VaultBackend(KMSBackend):
    def __init__(self, url: str, key_id: str):
        import hvac
        self._client = hvac.Client(url=url)
        self._key_id = key_id or "c2-dek"

    def wrap(self, dek: bytes, context: bytes) -> bytes:
        import base64
        resp = self._client.secrets.transit.encrypt_data(
            name=self._key_id,
            plaintext=base64.b64encode(dek).decode(),
            context=base64.b64encode(context).decode(),
        )
        return resp["data"]["ciphertext"].encode()

    def unwrap(self, wrapped: bytes, context: bytes) -> bytes:
        import base64
        resp = self._client.secrets.transit.decrypt_data(
            name=self._key_id,
            ciphertext=wrapped.decode(),
            context=base64.b64encode(context).decode(),
        )
        return base64.b64decode(resp["data"]["plaintext"])


_backend: Optional[KMSBackend] = None


def get_backend() -> KMSBackend:
    global _backend
    if _backend is None:
        provider = Config.KMS_PROVIDER
        if provider == "aws-kms":
            _backend = AWSKMSBackend(Config.KMS_KEY_ID)
        elif provider == "vault":
            _backend = VaultBackend(Config.KMS_URL, Config.KMS_KEY_ID)
        else:
            _backend = LocalKEKBackend(Config.MASTER_KEY)
        logger.info("KMS backend: %s", _backend.__class__.__name__)
    return _backend
