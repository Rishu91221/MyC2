import logging

from extensions import db
from models_ratchet import DeviceRatchetState

logger = logging.getLogger("C2-MultiRegion")


class RegionRouter:
    def __init__(self, regions: list, primary: str,
                 health_check_interval: int = 30):
        self.regions = regions
        self.primary = primary
        self._region_health = {r: True for r in regions}

    def region_for_device(self, device_id: str) -> str:
        import hashlib
        h = int(hashlib.sha256(device_id.encode()).hexdigest()[:8], 16)
        assigned = self.regions[h % len(self.regions)]
        if self._region_health.get(assigned, False):
            return assigned
        for r in self.regions:
            if self._region_health.get(r, False):
                return r
        return self.primary

    def mark_unhealthy(self, region: str) -> None:
        self._region_health[region] = False

    def mark_healthy(self, region: str) -> None:
        self._region_health[region] = True
