from config import Config
from crypto_layer import derive_route, derive_header


def _r(name: str) -> str:
    return derive_route(Config.ROUTE_SEED, name)


def _h(name: str) -> str:
    return derive_header(Config.ROUTE_SEED, name)


ROUTES = {
    "health":          _r("health"),
    "handshake":       _r("handshake"),
    "poll":            _r("poll"),
    "ack":             _r("ack"),
    "report":          _r("report"),
    "chunk_begin":     _r("chunk_begin"),
    "chunk_append":    _r("chunk_append"),
    "chunk_commit":    _r("chunk_commit"),
    "chunk_abort":     _r("chunk_abort"),
    "batch":           _r("batch"),
    "operator_login":  _r("operator_login"),
    "set_command":     _r("set_command"),
    "view_loot":       _r("view_loot"),
    "request_decrypt": _r("request_decrypt"),
    "decrypt_status":  _r("decrypt_status"),
    "dashboard":       _r("dashboard"),
    "deadman":         _r("deadman"),
    "attest":          _r("attest"),
    "audit_anchor":    _r("audit_anchor"),
    "audit_verify":    _r("audit_verify"),
}

HEADERS = {
    "device_id":  _h("device_id"),
    "psk":        _h("psk"),
    "timestamp":  _h("timestamp"),
    "counter":    _h("counter"),
    "signature":  _h("signature"),
    "protocol":   _h("protocol"),
    "session":    _h("session"),
    "request_id": _h("request_id"),
    "sealed_id":  _h("sealed_id"),
    "attestation": _h("attestation"),
}
