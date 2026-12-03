import json
from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class DetectionIndicator:
    category: str
    name: str
    description: str
    severity: str
    data_source: str
    signature: Optional[str] = None
    mitre_id: Optional[str] = None


DETECTION_MATRIX = [
    DetectionIndicator("network", "ja3_c2_client",
                       "JA3 fingerprint of implant TLS client",
                       "high", "network", "ja3: <hash>", "T1071.001"),
    DetectionIndicator("network", "beacon_periodicity",
                       "Periodic beacon with jitter",
                       "medium", "network",
                       "sigma rule: beacon_periodicity", "T1071"),
    DetectionIndicator("network", "dns_txt_tunnel",
                       "Large TXT responses; high-entropy labels",
                       "high", "dns", "sigma rule: dns_txt_tunnel",
                       "T1071.004"),
    DetectionIndicator("network", "domain_fronting",
                       "SNI/Host mismatch; TLS to CDN with unexpected Host",
                       "high", "network", "sigma rule: domain_fronting",
                       "T1090.004"),
    DetectionIndicator("endpoint", "process_injection",
                       "Implant injects into legitimate process",
                       "critical", "endpoint", "edr rule: injection",
                       "T1055"),
    DetectionIndicator("endpoint", "persistence_service",
                       "Implant installs persistence",
                       "high", "endpoint", "edr rule: persistence",
                       "T1543"),
    DetectionIndicator("auth", "webauthn_anomaly",
                       "WebAuthn assertion from unexpected origin",
                       "high", "auth", "siem rule: webauthn_anomaly",
                       "T1556"),
]


def generate_matrix(format: str = "json") -> str:
    if format == "json":
        return json.dumps([asdict(d) for d in DETECTION_MATRIX], indent=2)
    elif format == "sigma":
        return _to_sigma(DETECTION_MATRIX)
    elif format == "yara":
        return _to_yara(DETECTION_MATRIX)
    raise ValueError(f"unknown format: {format}")


def _to_sigma(indicators: list) -> str:
    rules = []
    for i in indicators:
        if i.category != "network":
            continue
        rules.append(f"""
title: {i.name}
id: {abs(hash(i.name)) % (10**8)}
status: experimental
description: {i.description}
logsource:
  category: {i.data_source}
detection:
  selection:
    event: {i.name}
  condition: selection
level: {i.severity}
tags:
  - attack.{i.mitre_id or 'unknown'}
""")
    return "\n---\n".join(rules)


def _to_yara(indicators: list) -> str:
    rules = []
    for i in indicators:
        if i.category != "endpoint":
            continue
        rules.append(f"""
rule {i.name}
{{
    meta:
        description = "{i.description}"
        severity = "{i.severity}"
    strings:
        $a = "{i.signature or i.name}" ascii wide
    condition:
        any of them
}}
""")
    return "\n".join(rules)
