import json


def test_handshake_success(client, device, routes, signed_headers):
    path = routes.route("handshake")
    body = json.dumps({
        "protocol_versions": [3, 4],
        "capabilities": ["command_result", "chunked_report"],
    }).encode()
    r = client.post(path, data=body, headers=signed_headers(
        "POST", path, body))
    assert r.status_code == 200, r.data
    data = r.get_json()
    assert data["protocol_version"] in (3, 4)
    assert "beacon_interval" in data


def test_handshake_no_common_protocol(client, device, routes,
                                      signed_headers):
    path = routes.route("handshake")
    body = json.dumps({
        "protocol_versions": [99, 100],
        "capabilities": [],
    }).encode()
    r = client.post(path, data=body, headers=signed_headers(
        "POST", path, body))
    assert r.status_code == 400


def test_handshake_bad_content_type(client, routes, signed_headers):
    path = routes.route("handshake")
    body = b"not json"
    h = signed_headers("POST", path, body)
    h["Content-Type"] = "text/plain"
    r = client.post(path, data=body, headers=h)
    assert r.status_code == 415


def test_handshake_updates_device(client, device, routes, signed_headers):
    from extensions import db
    from models import Device
    path = routes.route("handshake")
    body = json.dumps({
        "protocol_versions": [4],
        "capabilities": ["custom_cap"],
    }).encode()
    r = client.post(path, data=body, headers=signed_headers(
        "POST", path, body))
    assert r.status_code == 200
    dev = db.session.get(Device, device["device_id"])
    assert dev.protocol_version == 4
    assert "custom_cap" in dev.capabilities
