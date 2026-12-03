import time
import hashlib
import hmac as _hmac


def test_device_auth_success(client, device, routes, signed_headers):
    path = routes.route("poll")
    resp = client.get(path, headers=signed_headers("GET", path, b""))
    assert resp.status_code == 200


def test_device_auth_missing_headers(client, routes):
    resp = client.get(routes.route("poll"))
    assert resp.status_code == 401


def test_device_auth_replay_window(client, device, routes):
    from crypto_layer import device_auth_key
    path = routes.route("poll")
    old_ts = str(int(time.time()) - 10_000)
    counter = "1"
    body_hash = hashlib.sha256(b"").hexdigest()
    canonical = f"GET\n{path}\n{old_ts}\n{counter}\n{body_hash}".encode()
    key = device_auth_key(device["psk"], device["device_id"])
    sig = _hmac.new(key, canonical, hashlib.sha256).hexdigest()
    headers = {
        routes.header("device_id"): device["device_id"],
        routes.header("psk"): device["psk"],
        routes.header("timestamp"): old_ts,
        routes.header("counter"): counter,
        routes.header("signature"): sig,
    }
    assert client.get(path, headers=headers).status_code == 401


def test_device_counter_monotonic(client, device, routes):
    from crypto_layer import device_auth_key, sealed_sender_id
    path = routes.route("poll")
    ts = str(int(time.time()))
    counter = "999999"
    body_hash = hashlib.sha256(b"").hexdigest()
    canonical = f"GET\n{path}\n{ts}\n{counter}\n{body_hash}".encode()
    key = device_auth_key(device["psk"], device["device_id"])
    sig = _hmac.new(key, canonical, hashlib.sha256).hexdigest()
    sealed = sealed_sender_id(device["psk"], device["device_id"], 999999)
    headers = {
        routes.header("device_id"): device["device_id"],
        routes.header("psk"): device["psk"],
        routes.header("timestamp"): ts,
        routes.header("counter"): counter,
        routes.header("signature"): sig,
        routes.header("sealed_id"): sealed,
    }
    assert client.get(path, headers=headers).status_code == 200
    assert client.get(path, headers=headers).status_code == 401


def test_operator_session(operator_token):
    from crypto_layer import verify_operator_session
    from config import Config
    data = verify_operator_session(Config.MASTER_KEY, operator_token,
                                    int(time.time()))
    assert data is not None
