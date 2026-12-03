import os
import time
import random
import statistics
from dataclasses import dataclass, field


@dataclass
class TrafficProfile:
    name: str
    req_sizes: list = field(default_factory=list)
    resp_sizes: list = field(default_factory=list)
    intervals: list = field(default_factory=list)
    record_sizes: list = field(default_factory=list)

    def sample_request_size(self) -> int:
        return random.choice(self.req_sizes) if self.req_sizes else 512

    def sample_response_size(self) -> int:
        return random.choice(self.resp_sizes) if self.resp_sizes else 4096

    def sample_interval(self) -> float:
        if not self.intervals:
            return 60.0
        mean = statistics.mean(self.intervals)
        return random.expovariate(1.0 / max(0.1, mean))


class TrafficShaper:
    def __init__(self, profile: TrafficProfile):
        self.profile = profile

    def pad_to(self, payload: bytes, target_size: int) -> bytes:
        if len(payload) >= target_size:
            return payload
        pad_len = target_size - len(payload) - 4
        if pad_len < 0:
            return payload
        import struct
        return payload + struct.pack(">I", pad_len) + os.urandom(pad_len)

    def shape_request(self, payload: bytes) -> bytes:
        return self.pad_to(payload, self.profile.sample_request_size())

    def shape_response(self, payload: bytes) -> bytes:
        return self.pad_to(payload, self.profile.sample_response_size())

    def sleep_until_next(self) -> None:
        time.sleep(max(0.1, self.profile.sample_interval()))
