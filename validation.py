import re
import base64
from typing import Any, Optional

DEVICE_ID_RE = re.compile(r"^[A-Za-z0-9_\-]{8,64}$")
OP_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.\-]{3,64}$")
UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)
DATA_TYPE_RE = re.compile(r"^[a-z0-9_]{1,50}$")


def valid_device_id(x: Any) -> bool:
    return isinstance(x, str) and bool(DEVICE_ID_RE.match(x))


def valid_operator_username(x: Any) -> bool:
    return isinstance(x, str) and bool(OP_USERNAME_RE.match(x))


def valid_uuid4(x: Any) -> bool:
    return isinstance(x, str) and bool(UUID_RE.match(x))


def valid_data_type(x: Any) -> bool:
    return isinstance(x, str) and bool(DATA_TYPE_RE.match(x))


def as_str(x: Any, max_len: int, allow_empty: bool = False) -> Optional[str]:
    if not isinstance(x, str):
        return None
    if not allow_empty and not x.strip():
        return None
    if len(x) > max_len:
        return None
    return x


def as_int(x: Any, lo: int, hi: int) -> Optional[int]:
    if isinstance(x, bool):
        return None
    if not isinstance(x, int):
        return None
    if x < lo or x > hi:
        return None
    return x


def as_b64(x: Any, max_len: int) -> Optional[str]:
    if not isinstance(x, str):
        return None
    if len(x) > max_len:
        return None
    try:
        base64.b64decode(x, validate=True)
    except Exception:
        return None
    return x


def as_bool(x: Any) -> Optional[bool]:
    if isinstance(x, bool):
        return x
    return None


def as_list_of_str(x: Any, max_items: int,
                   max_len: int) -> Optional[list]:
    if not isinstance(x, list):
        return None
    if len(x) > max_items:
        return None
    out = []
    for item in x:
        if not isinstance(item, str) or len(item) > max_len:
            return None
        out.append(item)
    return out


def as_list_of_int(x: Any, max_items: int, lo: int,
                   hi: int) -> Optional[list]:
    if not isinstance(x, list):
        return None
    if len(x) > max_items:
        return None
    out = []
    for item in x:
        if isinstance(item, bool) or not isinstance(item, int):
            return None
        if item < lo or item > hi:
            return None
        out.append(item)
    return out
