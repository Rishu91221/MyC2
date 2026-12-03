import os
import base64


def new_master_key() -> bytes:
    return os.urandom(32)


def new_route_seed() -> bytes:
    return os.urandom(32)


def new_psk() -> str:
    return base64.urlsafe_b64encode(os.urandom(32)).decode()
