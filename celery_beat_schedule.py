from celery.schedules import crontab
from config import Config

beat_schedule = {
    "cleanup-orphans": {
        "task": "c2.cleanup_orphans",
        "schedule": Config.CLEANUP_INTERVAL_SECONDS,
    },
    "audit-anchor": {
        "task": "c2.audit_anchor",
        "schedule": Config.AUDIT_ANCHOR_INTERVAL,
    },
    "device-health-sweep": {
        "task": "c2.device_health_sweep",
        "schedule": 300.0,
    },
    "key-rotation-check": {
        "task": "c2.key_rotation_check",
        "schedule": crontab(hour=3, minute=0),
    },
}
