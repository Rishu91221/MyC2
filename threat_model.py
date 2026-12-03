import json
from dataclasses import dataclass, asdict


@dataclass
class Threat:
    id: str
    category: str
    description: str
    components: list
    likelihood: str
    impact: str
    mitigations: list
    residual_risk: str


def _risk(likelihood: str, impact: str) -> str:
    score = {"low": 1, "medium": 2, "high": 3, "critical": 4}
    total = score[likelihood] * score[impact]
    if total >= 12:
        return "critical"
    if total >= 8:
        return "high"
    if total >= 4:
        return "medium"
    return "low"


THREATS = [
    Threat("S1", "Spoofing",
           "Attacker impersonates a device using a stolen PSK",
           ["auth.py", "handshake"], "medium", "high",
           ["PSK rotation", "Replay window + monotonic counter",
            "Sealed sender binding", "Hardware-backed attestation"],
           "low"),
    Threat("S2", "Spoofing",
           "Attacker impersonates an operator",
           ["auth.py", "operator_webauthn.py"], "medium", "critical",
           ["WebAuthn/FIDO2 hardware keys", "Short session TTL"],
           "low"),
    Threat("T1", "Tampering", "Attacker modifies loot in transit",
           ["crypto_layer.py", "double_ratchet.py"], "low", "high",
           ["AEAD (AES-GCM) with AAD binding", "Content SHA-256 verification",
            "Double Ratchet with header encryption"], "low"),
    Threat("T2", "Tampering", "Attacker modifies audit log entries",
           ["merkle_audit.py", "transparency_log.py"], "medium", "high",
           ["Merkle tree", "Ed25519-signed anchors",
            "External transparency log"], "low"),
    Threat("I1", "Information Disclosure", "Attacker reads loot at rest",
           ["crypto_layer.py", "kms.py"], "medium", "critical",
           ["Per-device DEK wrapped by KMS/HSM", "Envelope encryption",
            "DEK rotation with epoch history"], "low"),
    Threat("I2", "Information Disclosure",
           "Attacker reads ratchet state",
           ["double_ratchet.py", "ratchet_service.py"], "medium", "critical",
           ["Ratchet state encrypted under DEK", "DEK in HSM/KMS",
            "Ratchet state versioned"], "low"),
    Threat("D1", "Denial of Service",
           "Attacker floods the C2 with bogus requests",
           ["limiter", "app.py"], "high", "medium",
           ["Flask-Limiter per-IP", "Redis-backed rate limit",
            "Beacon jitter"], "low"),
    Threat("E1", "Elevation of Privilege",
           "Attacker escalates from viewer to admin",
           ["auth.py", "ROLE_RANK"], "low", "critical",
           ["Role ranking enforced", "Separate admin-only routes",
            "WebAuthn for admin login"], "low"),
]


def generate_threat_model(format: str = "json") -> str:
    data = []
    for t in THREATS:
        d = asdict(t)
        d["risk"] = _risk(t.likelihood, t.impact)
        data.append(d)
    if format == "json":
        return json.dumps(data, indent=2)
    elif format == "markdown":
        lines = ["# Threat Model\n",
                 "| ID | Category | Description | L | I | Risk |",
                 "|----|----------|-------------|---|---|------|"]
        for d in data:
            lines.append(
                f"| {d['id']} | {d['category']} | {d['description']} | "
                f"{d['likelihood']} | {d['impact']} | {d['risk']} |")
        return "\n".join(lines)
    raise ValueError(f"unknown format: {format}")
