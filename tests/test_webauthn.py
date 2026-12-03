def test_challenge_generation(app):
    from operator_webauthn import generate_challenge
    c1 = generate_challenge()
    c2 = generate_challenge()
    assert c1 != c2
    assert len(c1) >= 32


def test_verify_registration_challenge_mismatch(app, operator):
    from operator_webauthn import verify_registration
    import json, base64
    cd = base64.urlsafe_b64encode(json.dumps({
        "challenge": "wrong",
        "origin": "https://example.com",
        "type": "webauthn.create",
    }).encode()).decode()
    ok, reason = verify_registration(operator["username"], {
        "rawId": "abc",
        "clientDataJSON": cd,
        "response": {"attestationObject": "xyz"},
    }, expected_challenge="right")
    assert not ok
    assert reason == "challenge_mismatch"
