import json


def test_batch_validates_op_shape(client, device, routes, signed_headers):
    path = routes.route("batch")
    body = json.dumps({"ops": [{"bad": "shape"}]}).encode()
    r = client.post(path, data=body, headers=signed_headers(
        "POST", path, body))
    assert r.status_code == 400
