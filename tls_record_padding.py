import os
import logging

logger = logging.getLogger("C2-TLSPadding")


class TLSRecordPadder:
    def __init__(self, record_sizes: list):
        self.record_sizes = record_sizes or [16384]

    def pad_for_records(self, plaintext: bytes) -> bytes:
        import random
        import struct
        target = random.choice(self.record_sizes)
        overhead = 5 + 16
        usable = max(1, target - overhead)
        if len(plaintext) >= usable:
            return plaintext
        pad_len = usable - len(plaintext)
        return plaintext + struct.pack(">I", pad_len) + \
            os.urandom(max(0, pad_len - 4))
