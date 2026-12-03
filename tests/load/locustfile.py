import os
import json
import time
import base64
import random
import hashlib
import hmac

from locust import HttpUser, task, between

DEVICES = json.loads(os.environ.get("C2_LOAD_DEVICES", "[]"))
ROUTE_SEED = base64.b64decode(os.environ.get("C2_ROUTE_SEED", ""))


def _derive(seed: bytes, logical: str) -> str:
    return "/" + hmac.new(seed, logical.encode(),
                          hashlib.sha256).hexdigest()[:24]


def _header(seed: bytes, logical: str) -> str:
    h = hmac.new(seed, ("hdr:" + logical).encode(),
                 hashlib.sha256).hexdigest()
    return "X-" + h[:16].upper()


def _auth_key(psk: str, device_id: str) -> bytes:
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    from cryptography.hazmat.primitives import hashes
    return HKDF(algorithm=hashes.SHA256(), length=32,
                salt=device_id.encode(),
                info=b"c2-device-auth-v4").derive(psk.encode())


class ImplantUser(HttpUser):
    wait_time = between(5, 60)

    def on_start(self):
        if not DEVICES:
            raise RuntimeError("set C2_LOAD_DEVICES")
        cfg = random.choice(DEVICES)
        self.device_id = cfg["device_id"]
        self.psk = cfg["psk"]
        self.counter = 0
        self._post("handshake", {
            "protocol_versions": [3, 4],
            "capabilities": ["command_result"],
        })

    def _sign(self, method: str, path: str, body: bytes):
        self.counter += 1
        ts = str(int(time.time()))
        ctr = str(self.counter)
        body_hash = hashlib.sha256(body).hexdigest()
        canonical = f"{method}\n{path}\n{ts}\n{ctr}\n{body_hash}".encode()
        key = _auth_key(self.psk, self.device_id)
        sig = hmac.new(key, canonical, hashlib.sha256).hexdigest()
        return {
            _header(ROUTE_SEED, "device_id"): self.device_id,
            _header(ROUTE_SEED, "psk"): self.psk,
            _header(ROUTE_SEED, "timestamp"): ts,
            _header(ROUTE_SEED, "counter"): ctr,
            _header(ROUTE_SEED, "signature"): sig,
            "Content-Type": "application/json",
        }

    def _post(self, logical: str, payload: dict):
        path = _derive(ROUTE_SEED, logical)
        body = json.dumps(payload).encode()
        return self.client.post(path, data=body, headers=self._sign(
            "POST", path, body))

    def _get(self, logical: str):
        path = _derive(ROUTE_SEED, logical)
        return self.client.get(path, headers=self._sign("GET", path, b""))

    @task(10)
    def poll(self):
        self._get("poll")

    @task(1)
    def report(self):
        self._post("report", {
            "type": "generic_loot",
            "data": base64.b64encode(os.urandom(256)).decode(),
            "compressed": False,
        })
