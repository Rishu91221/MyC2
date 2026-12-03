import base64
import json
import time
import hashlib
import hmac as _hmac

from .crypto import (
    decrypt_command_v2, encrypt_loot, device_auth_key, sealed_sender_id,
    derive_header,
)


def _derive_route(seed: bytes, logical: str) -> str:
    return "/" + _hmac.new(seed, logical.encode(),
                            hashlib.sha256).hexdigest()[:24]


class MockImplant:
    def __init__(self, client, route_seed: bytes, device_id: str,
                 psk: str, dek: bytes):
        self.client = client
        self.route_seed = route_seed
        self.device_id = device_id
        self.psk = psk
        self.dek = dek
        self.counter = 0
        self.beacon_interval = 60

    def _signed_headers(self, method: str, path: str, body: bytes) -> dict:
        self.counter += 1
        ts = str(int(time.time()))
        ctr = str(self.counter)
        body_hash = hashlib.sha256(body).hexdigest()
        canonical = f"{method}\n{path}\n{ts}\n{ctr}\n{body_hash}".encode()
        sig = _hmac.new(device_auth_key(self.psk, self.device_id),
                        canonical, hashlib.sha256).hexdigest()
        sealed = sealed_sender_id(self.psk, self.device_id, self.counter)
        return {
            derive_header(self.route_seed, "device_id"): self.device_id,
            derive_header(self.route_seed, "psk"): self.psk,
            derive_header(self.route_seed, "timestamp"): ts,
            derive_header(self.route_seed, "counter"): ctr,
            derive_header(self.route_seed, "signature"): sig,
            derive_header(self.route_seed, "sealed_id"): sealed,
            "Content-Type": "application/json",
        }

    def _post(self, logical: str, payload: dict):
        path = _derive_route(self.route_seed, logical)
        body = json.dumps(payload).encode()
        return self.client.post(path, data=body,
                                headers=self._signed_headers("POST", path,
                                                              body))

    def _get(self, logical: str):
        path = _derive_route(self.route_seed, logical)
        return self.client.get(path, headers=self._signed_headers(
            "GET", path, b""))

    def handshake(self, capabilities=None) -> dict:
        resp = self._post("handshake", {
            "protocol_versions": [3, 4],
            "capabilities": capabilities or ["command_result",
                                              "chunked_report"],
        })
        assert resp.status_code == 200, f"handshake failed: {resp.data}"
        return resp.get_json()

    def poll(self) -> dict:
        resp = self._get("poll")
        assert resp.status_code == 200, f"poll failed: {resp.data}"
        return resp.get_json()

    def decrypt_command(self, data: dict):
        token = data.get("cmd")
        if not token:
            return None
        return decrypt_command_v2(self.dek, self.device_id, token,
                                   data["delivery_id"], data["command_id"])

    def ack(self, delivery_id, command_id, result_status="ok",
            result="", ratchet_seq=0) -> dict:
        resp = self._post("ack", {
            "delivery_id": delivery_id,
            "command_id": command_id,
            "result_status": result_status,
            "result": result,
            "ratchet_seq": ratchet_seq,
        })
        assert resp.status_code == 200, f"ack failed: {resp.data}"
        return resp.get_json()

    def report(self, data_type: str, payload: bytes) -> dict:
        blob = encrypt_loot(self.dek, self.device_id, payload)
        resp = self._post("report", {
            "type": data_type,
            "data": blob,
            "compressed": False,
        })
        assert resp.status_code == 200, f"report failed: {resp.data}"
        return resp.get_json()
